"""Score a test-case set 0–100 with plain code — no LLM.

This measures **structural completeness**, not whether the cases are correct: are the coverage
types represented, does every case state preconditions, does every step have an expected result,
do boundary cases actually probe boundaries, is there at least one negative case. A model grading
its own output is not a metric; deterministic code is. The weights live in ``SCORE_WEIGHTS``.
"""

from __future__ import annotations

import re

from ..config import SCORE_WEIGHTS
from ..models import CaseType, TestCase

_REQUIRED_TYPES = (CaseType.FUNCTIONAL, CaseType.NEGATIVE, CaseType.BOUNDARY, CaseType.SECURITY)

# Signals that a case actually probes a boundary. Matched as whole words / whole numbers, never as
# substrings: the bare "0" must match a standalone zero but NOT the "0" inside "HTTP 200" or "180",
# and "max" must not fire on "maximum" (so "maximum"/"minimum" are listed in their own right).
_BOUNDARY_SIGNALS = (
    "min",
    "minimum",
    "max",
    "maximum",
    "zero",
    "beyond",
    "limit",
    "boundary",
    "exceed",
    "exceeds",
    "0",
)
_BOUNDARY_RE = re.compile(
    r"(?<![a-z0-9])(?:" + "|".join(re.escape(s) for s in _BOUNDARY_SIGNALS) + r")(?![a-z0-9])",
    re.IGNORECASE,
)


def _has_boundary_signal(text: str) -> bool:
    """True if ``text`` names a boundary as a whole word or number (not a substring like 200)."""
    return bool(_BOUNDARY_RE.search(text))


def _fraction(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def score(cases: list[TestCase]) -> dict:
    """Return ``{"total": int, "breakdown": {component: earned_points}}``."""
    if not cases:
        return {"total": 0, "breakdown": {k: 0 for k in SCORE_WEIGHTS}}

    present_types = {c.type for c in cases}
    type_cov = _fraction(sum(t in present_types for t in _REQUIRED_TYPES), len(_REQUIRED_TYPES))

    with_preconditions = sum(1 for c in cases if c.preconditions)
    precond = _fraction(with_preconditions, len(cases))

    all_steps = [step for c in cases for step in c.steps]
    steps_with_expected = sum(1 for s in all_steps if s.expected.strip())
    step_exp = _fraction(steps_with_expected, len(all_steps))

    boundary_cases = [c for c in cases if c.type is CaseType.BOUNDARY]
    good_boundary = sum(
        1 for c in boundary_cases if _has_boundary_signal(c.name + " " + c.expected_result)
    )
    boundary = _fraction(good_boundary, len(boundary_cases))

    negative = 1.0 if any(c.type is CaseType.NEGATIVE for c in cases) else 0.0

    components = {
        "type_coverage": type_cov,
        "preconditions": precond,
        "step_expectations": step_exp,
        "boundary_signals": boundary,
        "negative_present": negative,
    }
    breakdown = {name: round(SCORE_WEIGHTS[name] * value) for name, value in components.items()}
    return {"total": sum(breakdown.values()), "breakdown": breakdown}
