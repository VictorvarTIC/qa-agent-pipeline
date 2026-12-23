"""The interface every LLM client implements, plus token/usage bookkeeping."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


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

    #: True when token counts are hand-authored (sample responses) rather than measured.
    approximate: bool

    def complete(
        self,
        *,
        model: str,
        system: list[dict],
        messages: list[dict],
        tag: str,
        max_tokens: int,
    ) -> LLMResponse: ...


def approx_tokens(text: str) -> int:
    """A rough token estimate (~4 chars/token) for sample responses and offline cost figures."""
    return max(1, len(text) // 4)
