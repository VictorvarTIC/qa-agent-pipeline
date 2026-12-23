from _fakes import QueueClient
from _scenarios import analyst, case, clarifier, critic, finding, reflector
from qa_agent_pipeline.pipeline.orchestrator import run_pipeline


def _run(responses):
    client = QueueClient(responses)
    result = run_pipeline(
        client,
        ticket="Extend the refund window",
        diff="REFUND_WINDOW_DAYS = 180",
        product_sections=[],
        module_sections=[],
    )
    return client, result


def test_reflector_skipped_when_first_critic_passes():
    client, result = _run([
        clarifier(),
        analyst([case("Refund within window")]),
        critic([], verdict="PASS"),
    ])
    assert result.verdict == "PASS"
    assert result.iterations == 1
    assert "reflector" not in client.calls


def test_reflector_runs_on_blocker_then_passes():
    client, result = _run([
        clarifier(),
        analyst([case("Refund within window")]),
        critic([finding("ticket", "BLOCKER", "missing 181-day rejection")]),
        reflector([case("Refund rejected past window", "boundary")]),
        critic([], verdict="PASS"),
    ])
    assert result.verdict == "PASS"
    assert result.iterations == 2
    assert "reflector" in client.calls
    assert len(result.cases) == 2  # original + the new case from the reflector


def test_verdict_computed_by_code_not_model():
    # The model claims PASS while reporting a BLOCKER; the code must compute FAIL and record it.
    client, result = _run([
        clarifier(),
        analyst([case("Refund within window")]),
        critic([finding("ticket", "BLOCKER")], verdict="PASS"),
        reflector([case("New case", "negative")]),
        critic([], verdict="PASS"),
    ])
    assert result.verdict == "PASS"  # final
    assert any("code computed FAIL" in d for d in result.divergence)
