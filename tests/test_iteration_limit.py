from _fakes import QueueClient
from _scenarios import analyst, case, clarifier, critic, finding, reflector
from qa_agent_pipeline.config import Settings
from qa_agent_pipeline.pipeline.orchestrator import run_pipeline


def test_iteration_limit_surfaces_remaining_findings():
    # Critic never passes; the loop must stop at the limit and surface what is left.
    responses = [
        clarifier(),
        analyst([case("Refund within window")]),
        critic([finding("ticket", "BLOCKER", "still missing")]),
        reflector([case("Attempted fix", "boundary")]),
        critic([finding("ticket", "BLOCKER", "still missing")]),
    ]
    client = QueueClient(responses)
    result = run_pipeline(
        client,
        ticket="t",
        diff="d",
        product_sections=[],
        module_sections=[],
        settings=Settings(max_iterations=2),
    )
    assert result.verdict == "FAIL"
    assert result.exhausted is True
    assert result.iterations == 2
    assert len(result.remaining_findings) == 1
    assert client.calls.count("critic") == 2
    assert client.calls.count("reflector") == 1
