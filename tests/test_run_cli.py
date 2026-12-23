import argparse
import json

from qa_agent_pipeline import cli
from qa_agent_pipeline.agents.base import AgentOutputError
from qa_agent_pipeline.exporters.file_exporter import render_json, save_cases
from qa_agent_pipeline.llm.base import TruncatedResponseError
from qa_agent_pipeline.llm.sample import SampleClient
from qa_agent_pipeline.models import CaseType, Priority, Step, TestCase

_TICKET = cli.EXAMPLES_DIR / "tickets" / "refund-window.md"
_DIFF = cli.EXAMPLES_DIR / "diffs" / "refund-window.diff"


def _args(out, backend="api"):
    return argparse.Namespace(
        ticket=str(_TICKET), diff=str(_DIFF), out=str(out), backend=backend
    )


# --- item 2: saving full cases -------------------------------------------------------------


def test_save_cases_writes_markdown_and_json_with_full_detail(tmp_path):
    case = TestCase(
        name="Refund at boundary",
        type=CaseType.BOUNDARY,
        priority=Priority.P1,
        preconditions=["A settled payment exists"],
        steps=[Step(action="Request a refund", expected="HTTP 201")],
        expected_result="accepted",
    )
    md, js = save_cases([case], tmp_path, "cases")
    assert md.exists() and js.exists()
    assert "**Preconditions:**" in md.read_text(encoding="utf-8")
    data = json.loads(js.read_text(encoding="utf-8"))
    assert data["test_cases"][0]["steps"][0]["expected"] == "HTTP 201"
    assert data["test_cases"][0]["preconditions"] == ["A settled payment exists"]


def test_render_json_roundtrips():
    case = TestCase(name="x", type=CaseType.FUNCTIONAL, priority=Priority.P2)
    assert json.loads(render_json([case]))["test_cases"][0]["name"] == "x"


def test_demo_out_saves_full_cases(tmp_path):
    assert cli.main(["demo", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "refund-window.md").exists()
    assert (tmp_path / "refund-window.json").exists()


def test_run_saves_full_cases_by_default(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(cli, "_build_live_client", lambda: SampleClient.from_file(cli._SAMPLE_FILE))
    assert cli.cmd_run(_args(tmp_path)) == 0
    data = json.loads((tmp_path / "refund-window.json").read_text(encoding="utf-8"))
    assert data["test_cases"][0]["preconditions"]  # full case detail persisted


def test_run_out_default_is_outputs_dir():
    parser_default = cli._DEFAULT_OUT_DIR
    assert parser_default == "outputs"


# --- item 6: error handling ----------------------------------------------------------------


def test_run_without_key_exits_2(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert cli.cmd_run(_args("")) == 2  # api backend requires the key


def test_claude_code_backend_does_not_require_key(monkeypatch, tmp_path):
    # The ANTHROPIC_API_KEY check must apply only to the api backend.
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(
        cli, "_build_claude_code_client", lambda: SampleClient.from_file(cli._SAMPLE_FILE)
    )
    assert cli.cmd_run(_args(tmp_path, backend="claude-code")) == 0
    assert (tmp_path / "refund-window.json").exists()


def test_run_missing_sdk_exits_2(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")

    def boom():
        raise RuntimeError("the Anthropic SDK is not installed")

    monkeypatch.setattr(cli, "_build_live_client", boom)
    assert cli.cmd_run(_args("")) == 2


def test_run_truncated_response_exits_1(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(cli, "_build_live_client", lambda: object())

    def boom(*args, **kwargs):
        raise TruncatedResponseError("cut off at max_tokens=16000")

    monkeypatch.setattr(cli, "run_pipeline", boom)
    assert cli.cmd_run(_args("")) == 1


def test_run_agent_output_error_exits_1(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(cli, "_build_live_client", lambda: object())

    def boom(*args, **kwargs):
        raise AgentOutputError("invalid output")

    monkeypatch.setattr(cli, "run_pipeline", boom)
    assert cli.cmd_run(_args("")) == 1


def test_map_run_error_distinguishes_truncation():
    code, message = cli._map_run_error(TruncatedResponseError("boom"))
    assert code == 1
    assert "max_tokens" in message


def test_map_run_error_passes_through_unknown():
    assert cli._map_run_error(ValueError("not ours")) is None
