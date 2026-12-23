from qa_agent_pipeline.cost.tracker import CostTracker, cost_of
from qa_agent_pipeline.llm.base import Usage


def test_cost_of_uses_per_token_prices():
    # 1M input tokens on Opus 5.6 at $4/1M = $4.00 exactly.
    assert cost_of("claude-opus-5-6", Usage(input_tokens=1_000_000)) == 4.0
    # Cache read is far cheaper than fresh input.
    assert cost_of("claude-opus-5-6", Usage(cache_read_tokens=1_000_000)) == 0.20


def test_unknown_model_costs_zero():
    assert cost_of("made-up-model", Usage(input_tokens=1_000_000)) == 0.0


def test_tracker_reports_cache_split_separately():
    tracker = CostTracker(approximate=True)
    tracker.record("analyst", "claude-opus-5-6",
                   Usage(input_tokens=1000, output_tokens=500,
                         cache_write_tokens=2000, cache_read_tokens=0))
    tracker.record("critic", "claude-opus-5-6",
                   Usage(input_tokens=1000, output_tokens=100,
                         cache_write_tokens=0, cache_read_tokens=2000))
    report = tracker.report()
    assert report["approximate"] is True
    assert len(report["rows"]) == 2
    assert report["rows"][0]["cache_write_tokens"] == 2000
    assert report["rows"][1]["cache_read_tokens"] == 2000
    assert report["total_usd"] > 0
