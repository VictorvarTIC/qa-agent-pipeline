import pytest
from pydantic import ValidationError

from qa_agent_pipeline.models import ClarifierOutput


def test_clarifier_rejects_empty_object():
    """An empty {} is not a valid clarification — the run must always have stated assumptions
    (and/or questions) to proceed under."""
    with pytest.raises(ValidationError):
        ClarifierOutput.model_validate({})
    with pytest.raises(ValidationError):
        ClarifierOutput.model_validate({"questions": [], "assumptions": []})


def test_clarifier_accepts_assumptions_only():
    out = ClarifierOutput.model_validate({"assumptions": ["proceed as UTC"]})
    assert out.assumptions == ["proceed as UTC"]
    assert out.questions == []


def test_clarifier_accepts_questions_only():
    out = ClarifierOutput.model_validate({"questions": ["Which timezone?"]})
    assert out.questions == ["Which timezone?"]
