"""Optional live backend that runs each agent through the Claude Code CLI (``claude -p``).

This lets a run use a **Claude subscription** instead of an ``ANTHROPIC_API_KEY``: Claude Code holds
the subscription credential and we never read it. Compared to the API backend the invocation is
heavily **isolated** so the model sees only our prompt — none of the host's project context:

* ``--system-prompt`` fully **replaces** the default system prompt, which drops CLAUDE.md, auto
  memory, and the dynamic env/cwd/git sections from context.
* ``--setting-sources ""`` loads **no** user/project/local settings — so no hooks.
* ``--strict-mcp-config`` with no ``--mcp-config`` means **no MCP** servers.
* ``--allowedTools NoSuchTool`` grants no real tool, and ``--disable-slash-commands`` turns off
  skills — all Claude Code tools are effectively off.
* the process runs from an **empty temporary directory**, so no project's files are in scope.
* ``ANTHROPIC_API_KEY`` is removed from the child environment, forcing the subscription path. We do
  **not** read Claude Code's own stored tokens.

``--bare`` is deliberately *not* used: it forces ``ANTHROPIC_API_KEY``/apiKeyHelper auth and never
reads the subscription login, which is the opposite of what this backend is for.

Cost is an **estimate at API list prices** (see ``cost/tracker.py``), not a charge — a subscription
run is not billed per token.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile

from .base import LLMResponse, TruncatedResponseError, Usage

DEFAULT_TIMEOUT_S = 180


class ClaudeCodeError(RuntimeError):
    """A ``claude -p`` invocation failed: binary missing, not signed in, rate limited, model
    unavailable, timed out, or it returned an error / non-JSON result."""


def _system_text(system: list[dict]) -> str:
    """Flatten the system content blocks into one string for ``--system-prompt``."""
    return "\n\n".join(b.get("text", "") for b in system if b.get("type") == "text")


def _prompt_text(messages: list[dict]) -> str:
    """Render the message list into a single prompt (``claude -p`` is one-shot).

    The usual case is a single user message; on a validation retry the list also carries the prior
    assistant reply and the correction, so we serialize the short transcript.
    """
    if len(messages) == 1:
        return messages[0]["content"]
    return "\n\n".join(f"[{m['role'].upper()}]\n{m['content']}" for m in messages)


class ClaudeCodeClient:
    """An ``LLMClient`` that shells out to ``claude -p`` and parses its JSON result."""

    approximate = True  # subscription run: cost is an API-price estimate, not a per-token charge
    cost_note = "estimate at API prices, not a charge (Claude Code subscription run)"

    def __init__(self, *, binary: str = "claude", timeout_s: int = DEFAULT_TIMEOUT_S) -> None:
        self._binary = binary
        self._timeout_s = timeout_s

    def complete(
        self,
        *,
        model: str,
        system: list[dict],
        messages: list[dict],
        tag: str,
        max_tokens: int,
    ) -> LLMResponse:
        # Resolve to a full path so Windows can launch the npm shim (claude.CMD) without a shell;
        # fall back to the bare name so a genuinely missing binary surfaces as a clean error below.
        exe = shutil.which(self._binary) or self._binary
        cmd = [
            exe,
            "-p",
            "--output-format",
            "json",
            "--model",
            model,
            "--system-prompt",
            _system_text(system),  # fully replace the default system prompt
            "--setting-sources",
            "",  # no user/project/local settings -> no hooks
            "--strict-mcp-config",  # no MCP (none passed via --mcp-config)
            "--allowedTools",
            "NoSuchTool",  # grant no real tool
            "--disable-slash-commands",  # no skills
        ]
        # Force the subscription path: strip ANTHROPIC_API_KEY from the child env. Do NOT read
        # Claude Code's own stored tokens. Run from an empty temp dir so no project files are seen.
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        with tempfile.TemporaryDirectory() as workdir:
            try:
                proc = subprocess.run(
                    cmd,
                    input=_prompt_text(messages),
                    capture_output=True,
                    text=True,
                    timeout=self._timeout_s,
                    cwd=workdir,
                    env=env,
                )
            except FileNotFoundError as exc:
                raise ClaudeCodeError(
                    "Claude Code CLI not found on PATH; install it and sign in, "
                    "or use --backend api with ANTHROPIC_API_KEY."
                ) from exc
            except subprocess.TimeoutExpired as exc:
                raise ClaudeCodeError(
                    f"{tag}: Claude Code timed out after {self._timeout_s}s"
                ) from exc

        return self._parse(proc, tag, model)

    def _parse(self, proc: subprocess.CompletedProcess, tag: str, model: str) -> LLMResponse:
        try:
            payload = json.loads(proc.stdout)
        except (json.JSONDecodeError, TypeError) as exc:
            detail = (proc.stderr or proc.stdout or "").strip()[:300]
            raise ClaudeCodeError(
                f"{tag}: Claude Code returned no JSON (exit {proc.returncode}): {detail}"
            ) from exc

        # Trust the result's own error flag, not just the exit code.
        if payload.get("is_error") or payload.get("subtype") != "success":
            reason = (
                payload.get("api_error_status")
                or payload.get("result")
                or payload.get("subtype")
                or "unknown error"
            )
            raise ClaudeCodeError(f"{tag}: Claude Code reported an error: {reason}")

        if payload.get("stop_reason") == "max_tokens":
            raise TruncatedResponseError(f"{tag}: the response was cut off at max_tokens")

        usage_data = payload.get("usage") or {}
        usage = Usage(
            input_tokens=usage_data.get("input_tokens", 0) or 0,
            output_tokens=usage_data.get("output_tokens", 0) or 0,
            cache_write_tokens=usage_data.get("cache_creation_input_tokens", 0) or 0,
            cache_read_tokens=usage_data.get("cache_read_input_tokens", 0) or 0,
        )
        return LLMResponse(text=payload.get("result", ""), usage=usage, model=model)
