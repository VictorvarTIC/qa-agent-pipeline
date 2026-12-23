import json
import pathlib
import subprocess
import types

import pytest

from qa_agent_pipeline.llm import claude_code_client as cc
from qa_agent_pipeline.llm.base import TruncatedResponseError

# A multiline system prompt, to prove the whole thing survives (the bug was truncation at the
# first newline when the prompt was passed as a command-line argument through claude.CMD).
_SYS = [{"type": "text", "text": "RULES line 1\nRULES line 2"}, {"type": "text", "text": "FORMAT"}]
_SYS_TEXT = "RULES line 1\nRULES line 2\n\nFORMAT"
_MSG = [{"role": "user", "content": "the task"}]
_SCHEMA = {"type": "object", "properties": {"x": {"type": "string"}}}


def _ok_json(result='{"x": 1}', structured=None):
    usage = {
        "input_tokens": 10,
        "output_tokens": 5,
        "cache_creation_input_tokens": 100,
        "cache_read_input_tokens": 0,
    }
    payload = {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "stop_reason": "end_turn",
        "result": result,
        "usage": usage,
    }
    if structured is not None:
        payload["structured_output"] = structured
    return json.dumps(payload)


def _fake_run(stdout, returncode=0, stderr=""):
    def run(cmd, **kwargs):
        run.cmd = cmd
        run.kwargs = kwargs
        # Read the prompt file now, while the temp dir still exists (it is cleaned up on return).
        if "--system-prompt-file" in cmd:
            path = cmd[cmd.index("--system-prompt-file") + 1]
            run.prompt_text = pathlib.Path(path).read_text(encoding="utf-8")
        return types.SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)

    return run


def test_system_prompt_is_passed_whole_via_a_file(monkeypatch):
    """The multiline prompt reaches the CLI in full, through --system-prompt-file (not an argv
    string that the .CMD shim would truncate at the first newline)."""
    fake = _fake_run(_ok_json())
    monkeypatch.setattr(cc.subprocess, "run", fake)

    cc.ClaudeCodeClient().complete(
        model="m", system=_SYS, messages=_MSG, tag="analyst", max_tokens=16000
    )
    cmd = fake.cmd
    assert "--system-prompt-file" in cmd
    assert "--system-prompt" not in cmd  # never the argv form
    assert fake.prompt_text == _SYS_TEXT  # whole multiline prompt, nothing dropped


def test_builds_isolated_command_and_strips_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "should-be-removed")
    fake = _fake_run(_ok_json())
    monkeypatch.setattr(cc.subprocess, "run", fake)

    resp = cc.ClaudeCodeClient().complete(
        model="claude-opus-5-6", system=_SYS, messages=_MSG, tag="analyst", max_tokens=16000
    )
    cmd = fake.cmd
    assert "-p" in cmd and "--output-format" in cmd and "json" in cmd
    assert "--setting-sources" in cmd and "" in cmd  # empty -> no user/project/local settings
    assert "--strict-mcp-config" in cmd and "--disable-slash-commands" in cmd
    # no tool granted, via --tools "" (not the old --allowedTools NoSuchTool)
    assert "--tools" in cmd
    assert "--allowedTools" not in cmd and "NoSuchTool" not in cmd
    assert "--bare" not in cmd  # --bare would force key auth, never the subscription
    assert cmd[cmd.index("--model") + 1] == "claude-opus-5-6"
    # key removed from child env; message via stdin (no shell); runs in a temp cwd; utf-8; timeout
    assert "ANTHROPIC_API_KEY" not in fake.kwargs["env"]
    assert fake.kwargs["input"] == "the task"
    assert fake.kwargs.get("shell", False) is False
    assert fake.kwargs["cwd"]
    assert fake.kwargs.get("encoding") == "utf-8"
    assert "timeout" in fake.kwargs
    # without a schema we fall back to the plain result text + usage mapping
    assert resp.text == '{"x": 1}'
    assert resp.usage.input_tokens == 10
    assert resp.usage.cache_write_tokens == 100


def test_json_schema_is_enforced_and_structured_output_is_read(monkeypatch):
    fake = _fake_run(_ok_json(structured={"x": "value"}))
    monkeypatch.setattr(cc.subprocess, "run", fake)

    resp = cc.ClaudeCodeClient().complete(
        model="m", system=_SYS, messages=_MSG, tag="t", max_tokens=100, response_schema=_SCHEMA
    )
    cmd = fake.cmd
    assert "--json-schema" in cmd
    assert json.loads(cmd[cmd.index("--json-schema") + 1]) == _SCHEMA
    # the enforced object is handed back as JSON text for the pipeline to validate
    assert json.loads(resp.text) == {"x": "value"}


def test_missing_structured_output_is_an_error(monkeypatch):
    """With a schema requested, a result lacking structured_output must raise — never silently
    fall back to scraping the free-form result text."""
    monkeypatch.setattr(cc.subprocess, "run", _fake_run(_ok_json()))  # no structured_output
    with pytest.raises(cc.ClaudeCodeError):
        cc.ClaudeCodeClient().complete(
            model="m", system=_SYS, messages=_MSG, tag="t", max_tokens=1, response_schema=_SCHEMA
        )


def test_no_json_schema_flag_when_no_schema(monkeypatch):
    fake = _fake_run(_ok_json())
    monkeypatch.setattr(cc.subprocess, "run", fake)
    cc.ClaudeCodeClient().complete(model="m", system=_SYS, messages=_MSG, tag="t", max_tokens=1)
    assert "--json-schema" not in fake.cmd


def test_retry_transcript_is_rendered_to_stdin(monkeypatch):
    fake = _fake_run(_ok_json())
    monkeypatch.setattr(cc.subprocess, "run", fake)
    cc.ClaudeCodeClient().complete(
        model="m",
        system=_SYS,
        messages=[
            {"role": "user", "content": "A"},
            {"role": "assistant", "content": "B"},
            {"role": "user", "content": "C"},
        ],
        tag="t",
        max_tokens=100,
    )
    assert "[USER]\nA" in fake.kwargs["input"]
    assert "[ASSISTANT]\nB" in fake.kwargs["input"]


def test_is_error_true_raises(monkeypatch):
    payload = json.dumps(
        {"type": "result", "subtype": "error_during_execution", "is_error": True, "result": "boom"}
    )
    monkeypatch.setattr(cc.subprocess, "run", _fake_run(payload))
    with pytest.raises(cc.ClaudeCodeError):
        cc.ClaudeCodeClient().complete(model="m", system=_SYS, messages=_MSG, tag="t", max_tokens=1)


def test_non_json_output_raises(monkeypatch):
    monkeypatch.setattr(cc.subprocess, "run", _fake_run("not json", returncode=1, stderr="bad"))
    with pytest.raises(cc.ClaudeCodeError):
        cc.ClaudeCodeClient().complete(model="m", system=_SYS, messages=_MSG, tag="t", max_tokens=1)


def test_missing_binary_raises(monkeypatch):
    def run(cmd, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(cc.subprocess, "run", run)
    with pytest.raises(cc.ClaudeCodeError):
        cc.ClaudeCodeClient().complete(model="m", system=_SYS, messages=_MSG, tag="t", max_tokens=1)


def test_timeout_raises(monkeypatch):
    def run(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, 180)

    monkeypatch.setattr(cc.subprocess, "run", run)
    with pytest.raises(cc.ClaudeCodeError):
        cc.ClaudeCodeClient(timeout_s=180).complete(
            model="m", system=_SYS, messages=_MSG, tag="t", max_tokens=1
        )


def test_max_tokens_stop_reason_raises_truncation(monkeypatch):
    payload = json.dumps(
        {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "stop_reason": "max_tokens",
            "result": "partial",
            "usage": {},
        }
    )
    monkeypatch.setattr(cc.subprocess, "run", _fake_run(payload))
    with pytest.raises(TruncatedResponseError):
        cc.ClaudeCodeClient().complete(model="m", system=_SYS, messages=_MSG, tag="t", max_tokens=1)
