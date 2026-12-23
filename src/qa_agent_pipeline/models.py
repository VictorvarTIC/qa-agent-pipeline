"""Typed schemas for every structured message in the pipeline.

Each agent must return JSON that validates against one of these models. Validation is what makes
the pipeline robust to an LLM returning "almost JSON": a bad response is caught, retried once,
then surfaced as a clean error instead of a traceback (see agents/base.py).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class CaseType(StrEnum):
    FUNCTIONAL = "functional"
    NEGATIVE = "negative"
    BOUNDARY = "boundary"
    SECURITY = "security"
    E2E = "e2e"


class Priority(StrEnum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class Severity(StrEnum):
    BLOCKER = "BLOCKER"
    MAJOR = "MAJOR"
    MINOR = "MINOR"


class Change(StrEnum):
    """How a case changed in the latest iteration (used for [NEW]/[UPD] tags)."""

    NONE = ""
    NEW = "NEW"
    UPD = "UPD"


class Step(BaseModel):
    action: str
    expected: str


class TestCase(BaseModel):
    __test__ = False  # not a pytest test class, despite the name

    name: str
    type: CaseType
    priority: Priority
    preconditions: list[str] = Field(default_factory=list)
    steps: list[Step] = Field(default_factory=list)
    expected_result: str = ""
    tags: list[str] = Field(default_factory=list)
    change: Change = Change.NONE


class ClarifierOutput(BaseModel):
    """What the Clarifier produces: questions a human should answer, and the assumptions the
    rest of the run proceeds under when no human is in the loop."""

    questions: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _not_empty(self) -> ClarifierOutput:
        # An empty `{}` is not a valid clarification: the Clarifier must always state the
        # assumptions the run proceeds under, and/or the questions a human should answer.
        if not self.questions and not self.assumptions:
            raise ValueError("clarifier output is empty: give at least one question or assumption")
        return self


class AnalystOutput(BaseModel):
    test_cases: list[TestCase] = Field(default_factory=list)


class Finding(BaseModel):
    case_name: str
    severity: Severity
    problem: str
    suggestion: str = ""


class CriticOutput(BaseModel):
    """The Critic only *finds* problems — it never rewrites cases. ``model_verdict`` is advisory;
    the pipeline computes the real PASS/FAIL from the findings' severities (see pipeline)."""

    findings: list[Finding] = Field(default_factory=list)
    model_verdict: str | None = None


class ReflectorOutput(BaseModel):
    """The reworked cases the Reflector returns. Only cases it changed or added appear here."""

    test_cases: list[TestCase] = Field(default_factory=list)
