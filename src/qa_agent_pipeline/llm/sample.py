"""Offline client that replays hand-written *sample responses*.

These responses are written by hand to demonstrate a full run without an API key or network, so
the token counts and costs they carry are **approximate** — labelled as such everywhere they
surface. The scenario is an ordered list of turns; each ``complete`` call consumes the next one
and checks its tag matches the agent being run, which keeps the demo in sync with the pipeline.
"""

from __future__ import annotations

import json
from pathlib import Path

from .base import LLMResponse, Usage, approx_tokens


class SampleScenarioError(RuntimeError):
    """Raised when the pipeline asks for a turn the sample scenario does not provide, or the
    next sample turn is for a different agent than the one running."""


class SampleClient:
    """Replays a scenario file of sample responses in order."""

    approximate = True

    def __init__(self, turns: list[dict]):
        self._turns = turns
        self._index = 0

    @classmethod
    def from_file(cls, path: str | Path) -> SampleClient:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(data["turns"])

    def complete(
        self,
        *,
        model: str,
        system: list[dict],
        messages: list[dict],
        tag: str,
        max_tokens: int,
        response_schema: dict | None = None,  # ignored: sample turns are pre-written
    ) -> LLMResponse:
        if self._index >= len(self._turns):
            raise SampleScenarioError(
                f"sample scenario is exhausted but the pipeline asked for '{tag}'"
            )
        turn = self._turns[self._index]
        if turn["tag"] != tag:
            raise SampleScenarioError(
                f"next sample turn is '{turn['tag']}' but the pipeline asked for '{tag}'"
            )
        self._index += 1
        text = turn["text"]
        usage_data = turn.get("usage")
        if usage_data:
            usage = Usage(**usage_data)
        else:
            usage = Usage(input_tokens=approx_tokens(str(system) + str(messages)),
                          output_tokens=approx_tokens(text))
        return LLMResponse(text=text, usage=usage, model=model)
