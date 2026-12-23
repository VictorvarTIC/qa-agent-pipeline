import json
import subprocess
import types

import pytest

from qa_agent_pipeline.llm import claude_code_client as cc
from qa_agent_pipeline.llm.base import TruncatedResponseError

_SYS = [{"type": "text", "text": "RULES"}, {"type": "text", "text": "FORMAT"}]
_MSG = [{"role": "user", "content": "the task"}]


def _ok_json(result='{"x": 1}'):
    usage = {
        "input_tokens": 10,
        "output_tokens": 5,
        "cache_creation_input_tokens": 100,
        "cache_read_input_tokens": 0,
    }
    return json.dumps(
        {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "stop_reason": "end_turn",
            "result": result,
            "usage": usage,
        }
    )


def _fake_run(stdout, returncode=0, stderr=""):
    def run(cmd, **kwargs):
        run.cmd = cmd
        run.kwargs = kwargs
        return types.SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)

    return run


def test_builds_isolated_command_and_strips_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "should-be-removed")
    fake = _fake_run(_ok_json())
    monkeypatch.setattr(cc.subprocess, "run", fake)

    resp = cc.ClaudeCodeClient().complete(
        model="claude-opus-5-6", system=_SYS, messages=_MSG, tag="analyst", max_tokens=16000
    )
    cmd = fake.cmd
    # subscription-isolation flags present; --bare deliberately absent
    assert "-p" in cmd and "--output-format" in cmd and "json" in cmd
    assert "--system-prompt" in cmd and "RULES\n\nFORMAT" in cmd
    assert "--setting-sources" in cmd and "" in cmd  # empty -> no user/project/local settings
    assert "--strict-mcp-config" in cmd and "--disable-slash-commands" in cmd
    assert "--allowedTools" in cmd and "NoSuchTool" in cmd
    assert "--bare" not in cmd
    assert cmd[cmd.index("--model") + 1] == "claude-opus-5-6"
    # key removed from child env; message via stdin (no shell); runs in a temp cwd; has a timeout
    assert "ANTHROPIC_API_KEY" not in fake.kwargs["env"]
    assert fake.kwargs["input"] == "the task"
    assert fake.kwargs.get("shell", False) is False
    assert fake.kwargs["cwd"]
    assert "timeout" in fake.kwargs
    # parsed result + usage mapped
    assert resp.text == '{"x": 1}'
    assert resp.usage.input_tokens == 10
    assert resp.usage.cache_write_tokens == 100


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
