"""The real client. Only used for a live run; never imported by the demo or the tests.

Requires the optional ``[live]`` extra (``pip install -e ".[live]"``) and ``ANTHROPIC_API_KEY``.
The SDK is imported lazily so the package works without it installed.
"""

from __future__ import annotations

from .base import LLMResponse, TruncatedResponseError, Usage


class AnthropicClient:
    """Thin wrapper over the official Anthropic SDK with per-call model selection."""

    approximate = False

    def __init__(self) -> None:
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - exercised only in a live install
            raise RuntimeError(
                "the Anthropic SDK is not installed; install the live extra: "
                'pip install -e ".[live]"'
            ) from exc
        # The key is read from ANTHROPIC_API_KEY by the SDK; we never read or log it ourselves.
        self._client = anthropic.Anthropic()

    def complete(
        self,
        *,
        model: str,
        system: list[dict],
        messages: list[dict],
        tag: str,
        max_tokens: int,
        response_schema: dict | None = None,  # unused here; the pipeline validates the reply
    ) -> LLMResponse:  # pragma: no cover - requires network + key
        response = self._client.messages.create(
            model=model,
            max_tokens=max_tokens,
            thinking={"type": "adaptive"},
            system=system,
            messages=messages,
        )
        if getattr(response, "stop_reason", None) == "max_tokens":
            raise TruncatedResponseError(
                f"{tag}: the response was cut off at max_tokens={max_tokens}; "
                "raise QA_MAX_TOKENS and retry"
            )
        text = "".join(block.text for block in response.content if block.type == "text")
        u = response.usage
        usage = Usage(
            input_tokens=getattr(u, "input_tokens", 0) or 0,
            output_tokens=getattr(u, "output_tokens", 0) or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
        )
        return LLMResponse(text=text, usage=usage, model=model)
