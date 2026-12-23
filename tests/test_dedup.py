from qa_agent_pipeline.evaluation.dedup import find_duplicates, jaccard
from qa_agent_pipeline.models import CaseType, Priority, TestCase


def _case(name):
    return TestCase(name=name, type=CaseType.FUNCTIONAL, priority=Priority.P2)


def test_jaccard_basics():
    assert jaccard(frozenset("ab"), frozenset("ab")) == 1.0
    assert jaccard(frozenset("ab"), frozenset("cd")) == 0.0


def test_near_duplicate_names_are_flagged():
    cases = [
        _case("Refund accepted within the window"),
        _case("Refund accepted within window"),  # same tokens after stopword removal
        _case("Currency mismatch is rejected"),
    ]
    pairs = find_duplicates(cases, threshold=0.6)
    assert len(pairs) == 1
    assert {pairs[0].first, pairs[0].second} == {
        "Refund accepted within the window",
        "Refund accepted within window",
    }


def test_distinct_names_not_flagged():
    cases = [_case("Refund window boundary"), _case("Currency mismatch rejected")]
    assert find_duplicates(cases, threshold=0.6) == []
