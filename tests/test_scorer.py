from qa_agent_pipeline.evaluation.scorer import _has_boundary_signal, score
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


def test_http_200_is_not_a_boundary_signal():
    # The bare "0" must not match the "0" inside "200" or "180".
    assert _has_boundary_signal("expected HTTP 200") is False
    assert _has_boundary_signal("refund requested after 180 days") is False


def test_real_boundary_signals_match_as_whole_words_and_numbers():
    assert _has_boundary_signal("accepted at the maximum window") is True
    assert _has_boundary_signal("a refund of 0 is rejected") is True
    assert _has_boundary_signal("one day beyond the limit") is True
    assert _has_boundary_signal("minimum amount enforced") is True


def test_boundary_case_with_only_http_200_earns_no_boundary_points():
    # Name/expected carry no real boundary word, only "HTTP 200".
    cases = [_case("Case A", CaseType.BOUNDARY, expected="HTTP 200 returned")]
    result = score(cases)
    assert result["breakdown"]["boundary_signals"] == 0


def test_boundary_case_with_a_real_signal_earns_points():
    cases = [_case("Case A", CaseType.BOUNDARY, expected="at the maximum allowed window")]
    result = score(cases)
    assert result["breakdown"]["boundary_signals"] == 15
