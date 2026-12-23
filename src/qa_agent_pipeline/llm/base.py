"""The interface every LLM client implements, plus token/usage bookkeeping."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


class TruncatedResponseError(RuntimeError):
    """A model response was cut off because it hit ``max_tokens`` (stop_reason == "max_tokens").

    Treated separately from a schema failure: the output is incomplete, not malformed, so the fix
    is to raise ``QA_MAX_TOKENS`` rather than to retry the same request.
    """


@dataclass
class Usage:
    """Token counts for one call. Cache write/read are tracked separately so cost is honest."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0

    def __add__(self, other: Usage) -> Usage:
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_write_tokens=self.cache_write_tokens + other.cache_write_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
        )


@dataclass
class LLMResponse:
    text: str
    usage: Usage
    model: str


@runtime_checkable
class LLMClient(Protocol):
    """A minimal completion interface. ``system`` is a list of content blocks (stable blocks
    first, for prompt caching); ``tag`` names the call site for routing and cost attribution."""

    #: True when token counts are hand-written (sample responses) rather than measured.
    approximate: bool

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
        """Return a completion. ``response_schema`` is the JSON Schema the reply must match; a
        backend that can enforce it server-side (e.g. the Claude Code CLI's ``--json-schema``)
        should, and others may ignore it since the pipeline validates the reply regardless."""
        ...


def approx_tokens(text: str) -> int:
    """A rough token estimate (~4 chars/token) for sample responses and offline cost figures."""
    return max(1, len(text) // 4)
