"""Test doubles. Not collected by pytest (leading underscore)."""

from __future__ import annotations

from qa_agent_pipeline.llm.base import LLMResponse, Usage


class QueueClient:
    """Returns pre-scripted response texts in order, recording the tag of each call."""

    approximate = True

    def __init__(self, responses: list[str], usage: Usage | None = None):
        self._responses = list(responses)
        self._usage = usage or Usage(input_tokens=10, output_tokens=10)
        self.calls: list[str] = []

    def complete(
        self, *, model, system, messages, tag, max_tokens, response_schema=None
    ) -> LLMResponse:
        self.calls.append(tag)
        if not self._responses:
            raise AssertionError(f"QueueClient ran out of responses at tag '{tag}'")
        return LLMResponse(text=self._responses.pop(0), usage=self._usage, model=model)
