"""Accumulate token usage per agent and turn it into a cost, using the prices in config.

Cache-write and cache-read tokens are counted and priced separately from ordinary input tokens,
because they cost different amounts and because seeing the split is how you tell whether prompt
caching is actually helping.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..config import PRICES
from ..llm.base import Usage


@dataclass
class AgentCost:
    agent: str
    model: str
    usage: Usage
    cost_usd: float


def cost_of(model: str, usage: Usage) -> float:
    """USD cost of one usage record for a model. An unknown model costs 0."""
    price = PRICES.get(model)
    if price is None:
        return 0.0
    return (
        usage.input_tokens * price.input
        + usage.output_tokens * price.output
        + usage.cache_write_tokens * price.cache_write
        + usage.cache_read_tokens * price.cache_read
    ) / 1_000_000


@dataclass
class CostTracker:
    """Records usage per call and reports per-agent and total cost."""

    approximate: bool = False
    note: str = ""  # why the figure is approximate (e.g. "sample responses" / API-price estimate)
    _rows: list[AgentCost] = field(default_factory=list)

    def record(self, agent: str, model: str, usage: Usage) -> None:
        self._rows.append(AgentCost(agent, model, usage, cost_of(model, usage)))

    @property
    def total_usd(self) -> float:
        return sum(row.cost_usd for row in self._rows)

    @property
    def total_usage(self) -> Usage:
        total = Usage()
        for row in self._rows:
            total = total + row.usage
        return total

    def report(self) -> dict:
        """A serializable summary: one row per call, plus totals and the approximate flag."""
        return {
            "approximate": self.approximate,
            "note": self.note,
            "rows": [
                {
                    "agent": r.agent,
                    "model": r.model,
                    "input_tokens": r.usage.input_tokens,
                    "output_tokens": r.usage.output_tokens,
                    "cache_write_tokens": r.usage.cache_write_tokens,
                    "cache_read_tokens": r.usage.cache_read_tokens,
                    "cost_usd": round(r.cost_usd, 6),
                }
                for r in self._rows
            ],
            "total_usd": round(self.total_usd, 6),
        }
