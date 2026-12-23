"""The api backend (AnthropicClient) against a fake SDK: call shape, usage mapping, truncation.

No network and no key: a stand-in `anthropic` module is injected so the request-building and
response-parsing code runs under test. This does not exercise a live API call.
"""

import sys
import types

import pytest

from qa_agent_pipeline.llm.base import TruncatedResponseError


def _install_fake_anthropic(monkeypatch, response):
    """Inject a fake `anthropic` module; return a dict that captures messages.create(**kwargs)."""
    captured: dict = {}

    class FakeMessages:
        def create(self, **kwargs):
            captured.update(kwargs)
            return response

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.messages = FakeMessages()

    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(Anthropic=FakeClient))
    return captured


def _response(*, stop_reason="end_turn", blocks=None, usage=None):
    usage = usage or types.SimpleNamespace(
        input_tokens=11, output_tokens=7,
        cache_creation_input_tokens=3, cache_read_input_tokens=2,
    )
    return types.SimpleNamespace(stop_reason=stop_reason, content=blocks or [], usage=usage)


def test_request_shape_and_usage_mapping(monkeypatch):
    blocks = [
        types.SimpleNamespace(type="text", text="A"),
        types.SimpleNamespace(type="thinking", text="ignored"),  # non-text block dropped
        types.SimpleNamespace(type="text", text="B"),
    ]
    captured = _install_fake_anthropic(monkeypatch, _response(blocks=blocks))
    from qa_agent_pipeline.llm.anthropic_client import AnthropicClient

    out = AnthropicClient().complete(
        model="claude-opus-5-6",
        system=[{"type": "text", "text": "S"}],
        messages=[{"role": "user", "content": "u"}],
        tag="analyst",
        max_tokens=1234,
    )
    assert captured["model"] == "claude-opus-5-6"
    assert captured["max_tokens"] == 1234
    assert captured["thinking"] == {"type": "adaptive"}
    assert captured["system"] == [{"type": "text", "text": "S"}]
    assert captured["messages"] == [{"role": "user", "content": "u"}]
    # only text blocks are joined; usage fields map to the dataclass
    assert out.text == "AB"
    assert out.model == "claude-opus-5-6"
    assert out.usage.input_tokens == 11
    assert out.usage.output_tokens == 7
    assert out.usage.cache_write_tokens == 3
    assert out.usage.cache_read_tokens == 2


def test_max_tokens_stop_reason_raises_truncation(monkeypatch):
    _install_fake_anthropic(monkeypatch, _response(stop_reason="max_tokens", blocks=[]))
    from qa_agent_pipeline.llm.anthropic_client import AnthropicClient

    with pytest.raises(TruncatedResponseError):
        AnthropicClient().complete(
            model="m", system=[], messages=[], tag="t", max_tokens=5
        )
