"""Command line entry point: ``qa-pipeline demo | run | autotest``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .agents.base import AgentOutputError
from .context.loader import load_sections
from .dotenv import load_env
from .exporters.file_exporter import save_cases
from .exporters.file_source import FileTicketSource
from .exporters.playwright import write_spec
from .llm.base import TruncatedResponseError
from .llm.claude_code_client import ClaudeCodeClient, ClaudeCodeError
from .llm.sample import SampleClient
from .paths import EXAMPLES_DIR, PLAYWRIGHT_DIR
from .pipeline.orchestrator import PipelineResult, run_pipeline

_PRODUCT_DIR = EXAMPLES_DIR / "docs" / "demopay" / "product"
_MODULE_DIR = EXAMPLES_DIR / "docs" / "demopay" / "module_refunds"
_SAMPLE_FILE = EXAMPLES_DIR / "samples" / "refund-window.json"
_DEMO_TICKET = "refund-window"
_DEFAULT_OUT_DIR = "outputs"


def _demo_sections():
    return (
        load_sections(_PRODUCT_DIR, "product"),
        load_sections(_MODULE_DIR, "module"),
    )


def _print_report(result: PipelineResult, title: str) -> None:
    print(f"Ticket: {title}")
    print(f"Verdict: {result.verdict}  (iterations: {result.iterations})")
    if result.exhausted:
        print("Iteration limit reached — unresolved findings remain (listed below).")
    print(f"Structural score: {result.score['total']}/100  {result.score['breakdown']}")
    print(f"Cases: {len(result.cases)}")

    if result.assumptions:
        print("\nAssumptions the run proceeded under:")
        for a in result.assumptions:
            print(f"  - {a}")
    if result.questions:
        print("\nOpen questions for a human:")
        for q in result.questions:
            print(f"  - {q}")

    print("\nFinal test cases:")
    for c in result.cases:
        tag = f" [{c.change.value}]" if c.change.value else ""
        print(f"  - [{c.priority.value}] {c.name} ({c.type.value}){tag}")

    findings = result.remaining_findings or result.findings
    if findings:
        label = "Unresolved findings" if result.remaining_findings else "Findings (last round)"
        print(f"\n{label}:")
        for f in findings:
            print(f"  - {f.severity.value}: {f.case_name} — {f.problem}")

    if result.divergence:
        print("\nVerdict divergence (code trusted over the model):")
        for d in result.divergence:
            print(f"  - {d}")

    if result.duplicates:
        print("\nPossible duplicate cases:")
        for d in result.duplicates:
            print(f"  - {d.first} ~ {d.second} ({d.similarity})")

    cost = result.cost
    if cost.get("approximate"):
        note = f"  (approximate - {cost.get('note') or 'sample responses'})"
    else:
        note = ""
    print(f"\nEstimated cost: ${cost.get('total_usd', 0):.4f}{note}")
    for row in cost.get("rows", []):
        print(
            f"  - {row['agent']:<10} {row['model']:<18} "
            f"in={row['input_tokens']} out={row['output_tokens']} "
            f"cache_w={row['cache_write_tokens']} cache_r={row['cache_read_tokens']} "
            f"${row['cost_usd']:.4f}"
        )


def _save_outputs(result: PipelineResult, out_dir: str | Path, stem: str) -> list[Path]:
    paths = save_cases(result.cases, out_dir, stem)
    print("\nSaved full cases to:")
    for p in paths:
        print(f"  - {p}")
    return paths


def cmd_demo(args: argparse.Namespace) -> int:
    product, module = _demo_sections()
    src = FileTicketSource(EXAMPLES_DIR / "tickets", EXAMPLES_DIR / "diffs")
    ticket = src.load(_DEMO_TICKET)
    client = SampleClient.from_file(_SAMPLE_FILE)
    result = run_pipeline(
        client,
        ticket=ticket.description,
        diff=ticket.diff,
        product_sections=product,
        module_sections=module,
    )
    _print_report(result, ticket.title)
    if args.out:  # for the demo, saving is opt-in
        _save_outputs(result, args.out, _DEMO_TICKET)
    return 0


def _build_live_client():
    """Construct the real Anthropic client. Factored out so error handling can wrap it and tests
    can substitute a fake. Raises ImportError/RuntimeError when the ``[live]`` extra is missing."""
    from .llm.anthropic_client import AnthropicClient

    return AnthropicClient()


def _build_claude_code_client():
    """Construct the Claude Code (subscription) client. No API key required."""
    return ClaudeCodeClient()


def _map_run_error(exc: BaseException) -> tuple[int, str] | None:
    """Map a live-run exception to (exit_code, short_message), or None if it is not ours to handle.

    ``max_tokens`` truncation is handled on its own (the output is incomplete, not malformed).
    """
    if isinstance(exc, TruncatedResponseError):
        return 1, (
            f"A model response was cut off by max_tokens; raise QA_MAX_TOKENS and retry. ({exc})"
        )
    if isinstance(exc, AgentOutputError):
        return 1, f"An agent returned output that could not be parsed: {exc}"
    if isinstance(exc, ClaudeCodeError):
        return 1, f"The Claude Code backend failed: {exc}"
    try:
        from anthropic import APIError
    except Exception:
        APIError = None
    if APIError is not None and isinstance(exc, APIError):
        return 1, f"The model API request failed: {exc}"
    return None


def cmd_run(args: argparse.Namespace) -> int:
    # The ANTHROPIC_API_KEY check applies only to the api backend; claude-code uses a subscription.
    if args.backend == "api":
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print(
                "ANTHROPIC_API_KEY is not set. The api backend needs it; "
                "try --backend claude-code (subscription) or `qa-pipeline demo`."
            )
            return 2
        try:
            client = _build_live_client()
        except (ImportError, RuntimeError) as exc:
            print(f"A live run needs the [live] extra (`pip install -e \".[live]\"`): {exc}")
            return 2
    else:  # claude-code
        client = _build_claude_code_client()

    ticket_path = Path(args.ticket)
    try:
        description = ticket_path.read_text(encoding="utf-8")
        diff = Path(args.diff).read_text(encoding="utf-8") if args.diff else ""
        product, module = _demo_sections()
        result = run_pipeline(
            client,
            ticket=description,
            diff=diff,
            product_sections=product,
            module_sections=module,
        )
    except Exception as exc:  # noqa: BLE001 - mapped to a clean message or re-raised
        mapped = _map_run_error(exc)
        if mapped is None:
            raise
        code, message = mapped
        print(message)
        return code

    _print_report(result, ticket_path.stem)
    _save_outputs(result, args.out or _DEFAULT_OUT_DIR, ticket_path.stem)  # run always saves
    return 0


def cmd_autotest(_args: argparse.Namespace) -> int:
    product, module = _demo_sections()
    src = FileTicketSource(EXAMPLES_DIR / "tickets", EXAMPLES_DIR / "diffs")
    ticket = src.load(_DEMO_TICKET)
    client = SampleClient.from_file(_SAMPLE_FILE)
    result = run_pipeline(
        client,
        ticket=ticket.description,
        diff=ticket.diff,
        product_sections=product,
        module_sections=module,
    )
    dest = PLAYWRIGHT_DIR / "generated" / f"{_DEMO_TICKET}.spec.ts"
    path = write_spec(result.cases, _DEMO_TICKET, dest)
    print(f"Wrote {len(result.cases)} case scaffolds to {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    load_env()  # project-root .env; real env vars win; empty values ignored; values never printed

    parser = argparse.ArgumentParser(prog="qa-pipeline", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    demo_parser = sub.add_parser("demo", help="run the full pipeline offline on sample responses")
    demo_parser.add_argument(
        "--out", help="directory to save full cases (Markdown + JSON); off by default", default=""
    )

    run_parser = sub.add_parser("run", help="run against a real model")
    run_parser.add_argument("ticket", help="path to a ticket markdown file")
    run_parser.add_argument("--diff", help="path to a diff file", default="")
    run_parser.add_argument(
        "--backend",
        choices=["api", "claude-code"],
        default="api",
        help="model backend: 'api' (ANTHROPIC_API_KEY) or 'claude-code' (Claude subscription)",
    )
    run_parser.add_argument(
        "--out",
        help=f"directory to save full cases (Markdown + JSON); default {_DEFAULT_OUT_DIR}/",
        default="",
    )

    sub.add_parser("autotest", help="generate Playwright spec scaffolds from the demo cases")

    args = parser.parse_args(argv)
    handler = {"demo": cmd_demo, "run": cmd_run, "autotest": cmd_autotest}[args.command]
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
