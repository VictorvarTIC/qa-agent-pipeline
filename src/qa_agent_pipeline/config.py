"""Configuration: model prices, per-agent models, and tunable thresholds.

Prices and model IDs are verified against the official Anthropic documentation; the date of the
last check is in ``PRICES_CHECKED_ON``. Everything here is overridable via environment
variables so the pipeline can be re-tuned without code changes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

# --- Models & pricing ---------------------------------------------------------------------

PRICES_CHECKED_ON = "2026-12-23"  # re-verify against Anthropic docs and bump this date


@dataclass(frozen=True)
class ModelPricing:
    """USD per 1,000,000 tokens. Cache write is the first (uncached) write; cache read is a hit."""

    input: float
    output: float
    cache_write: float
    cache_read: float


# Source: Anthropic pricing documentation (verified on PRICES_CHECKED_ON). USD per 1M tokens.
# Cache-write is the model's 5-minute cache write (~1.25x input); cache-read is a cache hit.
# Claude Opus 5.6: input $4 / output $20 / 5m cache-write $5 / cache-hit $0.20 (0.05x input).
PRICES: dict[str, ModelPricing] = {
    "claude-opus-5-6": ModelPricing(input=4.00, output=20.00, cache_write=5.00, cache_read=0.20),
    "claude-sonnet-5-5": ModelPricing(input=2.00, output=10.00, cache_write=2.50, cache_read=0.10),
    "claude-haiku-5-5": ModelPricing(input=0.10, output=0.50, cache_write=0.125, cache_read=0.01),
}

# Prompt caching only activates above the model's minimum cacheable prefix. That minimum is
# model-dependent (roughly 512–4096 tokens); a shorter prefix silently will not cache. We order
# stable blocks first (see context/caching.py) so they cache once the prefix is long enough.
MIN_CACHEABLE_PREFIX_TOKENS = "512–4096 (model-dependent)"

# Default model per agent. The clarifier is a cheap, fast step; the reasoning agents use Opus.
# Override any of them with QA_MODEL_<AGENT> in the environment.
_DEFAULT_AGENT_MODELS = {
    "clarifier": "claude-haiku-5-5",
    "analyst": "claude-opus-5-6",
    "critic": "claude-opus-5-6",
    "reflector": "claude-opus-5-6",
}


def model_for(agent: str) -> str:
    """Resolve the model for an agent: QA_MODEL_<AGENT> env override, else the default."""
    env = os.environ.get(f"QA_MODEL_{agent.upper()}")
    if env:
        return env
    return _DEFAULT_AGENT_MODELS[agent]


# --- Pipeline thresholds ------------------------------------------------------------------


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass
class Settings:
    """All tunables in one place. Read from the environment, with safe defaults."""

    max_iterations: int = field(default_factory=lambda: _int_env("QA_MAX_ITERATIONS", 3))
    context_top_k: int = field(default_factory=lambda: _int_env("QA_CONTEXT_TOP_K", 4))
    domain_boost: float = field(default_factory=lambda: _float_env("QA_DOMAIN_BOOST", 5.0))
    dedup_threshold: float = field(default_factory=lambda: _float_env("QA_DEDUP_THRESHOLD", 0.7))
    max_tokens: int = field(default_factory=lambda: _int_env("QA_MAX_TOKENS", 16000))


# Domain vocabulary for the DemoPay refunds domain. Terms here get a TF-IDF boost so the context
# selector prefers documentation sections that actually talk about the business logic.
DOMAIN_WORDS: frozenset[str] = frozenset(
    {
        "refund",
        "refunds",
        "payment",
        "payments",
        "amount",
        "currency",
        "window",
        "partial",
        "full",
        "idempotency",
        "idempotent",
        "concurrent",
        "parallel",
        "status",
        "precision",
        "rounding",
        "remaining",
        "settled",
    }
)

# Score weights for the structural-completeness score (evaluation/scorer.py). They sum to 100.
SCORE_WEIGHTS: dict[str, int] = {
    "type_coverage": 30,  # functional / negative / boundary / security represented
    "preconditions": 20,  # every case states preconditions
    "step_expectations": 25,  # every step has an expected result
    "boundary_signals": 15,  # boundary cases mention min/max/zero/beyond
    "negative_present": 10,  # at least one negative case
}
