from qa_agent_pipeline.exporters.playwright import generate_spec
from qa_agent_pipeline.models import CaseType, Priority, Step, TestCase


def _case():
    # Name contains a backtick and a ${...} that would be dangerous if interpolated raw.
    return TestCase(
        name="Refund at `180` days ${x}",
        type=CaseType.BOUNDARY,
        priority=Priority.P1,
        preconditions=["A settled payment exists", "Refund window is 180 days"],
        steps=[
            Step(action="Request a refund for P", expected="HTTP 201"),
            Step(action="Approve the refund", expected="status completed"),
        ],
        expected_result="accepted at the boundary",
    )


def test_preconditions_and_each_step_become_test_steps():
    spec = generate_spec([_case()], "refund-window")
    assert "test.step('Preconditions'" in spec
    assert "test.step(`Step ${index + 1}: ${s.action}`" in spec
    assert "s.expected" in spec  # expected result carried into the step


def test_keeps_fixme_and_removes_name_length_check():
    spec = generate_spec([_case()], "refund-window")
    assert "test.fixme(" in spec
    # The meaningless name-length assertion is gone (the only `.length` left guards preconditions).
    assert "c.name.length" not in spec
    assert "toBeGreaterThan" not in spec


def test_case_text_is_escaped_in_json_not_interpolated_raw():
    spec = generate_spec([_case()], "refund-window")
    # The dangerous text appears only as a JSON string value in the data table...
    assert '"Refund at `180` days ${x}"' in spec
    # ...and the title is built from a runtime variable, so the text can't break out.
    assert "${c.name}" in spec


def test_full_case_data_present_in_table():
    spec = generate_spec([_case()], "refund-window")
    assert "Request a refund for P" in spec
    assert "A settled payment exists" in spec
    assert "steps:" in spec and "preconditions:" in spec
