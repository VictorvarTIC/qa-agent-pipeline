from qa_agent_pipeline.evaluation.scorer import score
from qa_agent_pipeline.models import CaseType, Priority, Step, TestCase


def _case(name, ctype, steps=(("do", "HTTP 200"),), preconditions=("ready",), expected="ok"):
    return TestCase(
        name=name,
        type=ctype,
        priority=Priority.P1,
        preconditions=list(preconditions),
        steps=[Step(action=a, expected=e) for a, e in steps],
        expected_result=expected,
    )


def test_empty_set_scores_zero():
    result = score([])
    assert result["total"] == 0


def test_full_coverage_scores_high():
    cases = [
        _case("Functional path", CaseType.FUNCTIONAL),
        _case("Boundary at min limit", CaseType.BOUNDARY, expected="min boundary enforced"),
        _case("Negative wrong type", CaseType.NEGATIVE),
        _case("Security injection", CaseType.SECURITY),
    ]
    result = score(cases)
    assert result["breakdown"]["type_coverage"] == 30  # all four types present
    assert result["breakdown"]["preconditions"] == 20
    assert result["breakdown"]["step_expectations"] == 25
    assert result["breakdown"]["negative_present"] == 10
    assert result["total"] >= 90


def test_missing_expectations_lose_step_points():
    case = TestCase(
        name="No expectations",
        type=CaseType.FUNCTIONAL,
        priority=Priority.P2,
        preconditions=["ready"],
        steps=[Step(action="do", expected="")],
        expected_result="ok",
    )
    result = score([case])
    assert result["breakdown"]["step_expectations"] == 0
