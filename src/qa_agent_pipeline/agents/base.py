"""The shared agent runner: build the prompt, call the model, validate the JSON, retry once.

An agent is a name, a model, and a prompt (its rules). ``run`` sends the stable rules as cached
system blocks and the task as a user message, then validates the reply against a Pydantic schema.
If validation fails it retries exactly once with the error fed back; a second failure raises a
clean ``AgentOutputError`` instead of a traceback.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from ..config import Settings, model_for
from ..context.caching import build_system_blocks
from ..llm.base import LLMClient
from ..paths import PROMPTS_DIR

FORMAT_REMINDER = (
    "Output format: reply with ONLY a single JSON object matching the schema described above. "
    "No prose, no explanation, no markdown, no code fences."
)

_FENCE_RE = re.compile(r"```(?:json)?\s*(.+?)```", re.DOTALL)


class AgentOutputError(RuntimeError):
    """The agent could not produce schema-valid output, even after one retry."""


def extract_json(text: str) -> str:
    """Pull the JSON object out of a model reply, tolerating code fences and surrounding prose."""
    candidate = text.strip()
    fenced = _FENCE_RE.search(candidate)
    if fenced:
        candidate = fenced.group(1).strip()
    start, end = candidate.find("{"), candidate.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("no JSON object found in model output")
    return candidate[start : end + 1]


def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")


@dataclass
class Agent:
    name: str
    model: str
    rules: str
    schema: type[BaseModel]

    @classmethod
    def create(cls, name: str, schema: type[BaseModel]) -> Agent:
        return cls(name=name, model=model_for(name), rules=load_prompt(name), schema=schema)

    def run(
        self,
        client: LLMClient,
        *,
        user_message: str,
        context_text: str = "",
        cost_tracker=None,
        settings: Settings | None = None,
    ) -> BaseModel:
        settings = settings or Settings()
        system = build_system_blocks(self.rules, FORMAT_REMINDER, context_text)
        messages = [{"role": "user", "content": user_message}]
        schema = self.schema.model_json_schema()
        last_error: Exception | None = None

        for _ in range(2):  # one initial attempt + one retry
            response = client.complete(
                model=self.model,
                system=system,
                messages=messages,
                tag=self.name,
                max_tokens=settings.max_tokens,
                response_schema=schema,
            )
            if cost_tracker is not None:
                cost_tracker.record(self.name, self.model, response.usage)
            try:
                return self.schema.model_validate_json(extract_json(response.text))
            except (ValidationError, ValueError, json.JSONDecodeError) as error:
                last_error = error
                messages = messages + [
                    {"role": "assistant", "content": response.text},
                    {
                        "role": "user",
                        "content": (
                            "That response did not match the required schema "
                            f"({error}). Reply again with ONLY valid JSON matching the schema."
                        ),
                    },
                ]

        raise AgentOutputError(f"{self.name}: invalid output after one retry ({last_error})")
