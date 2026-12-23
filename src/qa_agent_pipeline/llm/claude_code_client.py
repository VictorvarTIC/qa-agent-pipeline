"""Optional live backend that runs each agent through the Claude Code CLI (``claude -p``).

This lets a run use a **Claude subscription** instead of an ``ANTHROPIC_API_KEY``: Claude Code holds
the subscription credential and we never read it. Compared to the API backend the invocation is
heavily **isolated** so the model sees only our prompt — none of the host's project context:

* the system prompt is passed via ``--system-prompt-file`` (a UTF-8 temp file), which fully
  **replaces** the default system prompt — dropping CLAUDE.md, auto memory, and the dynamic
  env/cwd/git sections. A file, not ``--system-prompt``: on Windows the ``claude`` launcher is a
  ``.CMD`` npm shim, and a multiline string passed as a command-line argument is truncated by the
  batch layer at the first newline — which silently dropped most of the prompt *and* every flag
  placed after it. Reading the prompt from a file keeps all of it, with no newline on the argv.
* ``--setting-sources ""`` loads **no** user/project/local settings — so no hooks.
* ``--strict-mcp-config`` with no ``--mcp-config`` means **no MCP** servers.
* ``--tools ""`` grants no tool, and ``--disable-slash-commands`` turns off skills — all Claude
  Code tools are effectively off.
* the process runs from a separate **empty temporary directory** (the prompt file lives in its
  own temp dir), so no project's files are in scope.
* ``ANTHROPIC_API_KEY`` is removed from the child environment, forcing the subscription path. We do
  **not** read Claude Code's own stored tokens.

When the caller supplies a schema, ``--json-schema`` makes the CLI enforce structured output
server-side; we read the enforced object from the result's ``structured_output`` field and treat a
missing field as an error, so we never fall back to scraping free-form text. (The schema is a JSON
string on the command line; it was verified to survive the ``.CMD`` shim intact.)

``--bare`` is deliberately *not* used: it forces ``ANTHROPIC_API_KEY``/apiKeyHelper auth and never
reads the subscription login, which is the opposite of what this backend is for.

Cost is an **estimate at API list prices** (see ``cost/tracker.py``), not a charge — a subscription
run is not billed per token.
"""

from __future__ import annotations

import json
import os
import pathlib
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
        response_schema: dict | None = None,
    ) -> LLMResponse:
        # Resolve to a full path so Windows can launch the npm shim (claude.CMD) without a shell;
        # fall back to the bare name so a genuinely missing binary surfaces as a clean error below.
        exe = shutil.which(self._binary) or self._binary
        # Force the subscription path: strip ANTHROPIC_API_KEY from the child env. Do NOT read
        # Claude Code's own stored tokens.
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        # Two temp dirs: an EMPTY one as cwd (no project files in scope), and a separate one to
        # hold the system-prompt file (passing the prompt by file avoids the .CMD newline-
        # truncation that would otherwise drop most of the prompt and every flag after it).
        with tempfile.TemporaryDirectory() as workdir, tempfile.TemporaryDirectory() as promptdir:
            prompt_file = pathlib.Path(promptdir) / "system.txt"
            prompt_file.write_text(_system_text(system), encoding="utf-8")
            cmd = [
                exe,
                "-p",
                "--output-format",
                "json",
                "--model",
                model,
                "--system-prompt-file",
                str(prompt_file),  # fully replace the default prompt; read from a file, not argv
                "--setting-sources",
                "",  # no user/project/local settings -> no hooks
                "--strict-mcp-config",  # no MCP (none passed via --mcp-config)
                "--tools",
                "",  # grant no tool
                "--disable-slash-commands",  # no skills
            ]
            if response_schema is not None:
                # Enforce the schema server-side; result carries a `structured_output` object.
                cmd += ["--json-schema", json.dumps(response_schema)]
            try:
                proc = subprocess.run(
                    cmd,
                    input=_prompt_text(messages),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",  # keep UTF-8 regardless of the console code page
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

        return self._parse(proc, tag, model, require_structured=response_schema is not None)

    def _parse(
        self,
        proc: subprocess.CompletedProcess,
        tag: str,
        model: str,
        *,
        require_structured: bool,
    ) -> LLMResponse:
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

        if require_structured:
            # We asked for structured output via --json-schema: the enforced object must be here.
            # A missing field is an error, not a reason to scrape free-form text.
            structured = payload.get("structured_output")
            if structured is None:
                raise ClaudeCodeError(
                    f"{tag}: Claude Code returned no structured_output despite --json-schema; "
                    "the CLI may be too old or the model declined to produce it."
                )
            text = json.dumps(structured)  # hand the pipeline JSON to validate against its schema
        else:
            text = payload.get("result", "")

        return LLMResponse(text=text, usage=usage, model=model)
