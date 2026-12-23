"""Command line entry point: ``qa-pipeline demo | run | autotest``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .context.loader import load_sections
from .exporters.file_source import FileTicketSource
from .exporters.playwright import write_spec
from .llm.sample import SampleClient
from .paths import EXAMPLES_DIR, PLAYWRIGHT_DIR
from .pipeline.orchestrator import PipelineResult, run_pipeline

_PRODUCT_DIR = EXAMPLES_DIR / "docs" / "demopay" / "product"
_MODULE_DIR = EXAMPLES_DIR / "docs" / "demopay" / "module_refunds"
_SAMPLE_FILE = EXAMPLES_DIR / "samples" / "refund-window.json"
_DEMO_TICKET = "refund-window"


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
    note = "  (approximate - sample responses)" if cost.get("approximate") else ""
    print(f"\nEstimated cost: ${cost.get('total_usd', 0):.4f}{note}")
    for row in cost.get("rows", []):
        print(
            f"  - {row['agent']:<10} {row['model']:<18} "
            f"in={row['input_tokens']} out={row['output_tokens']} "
            f"cache_w={row['cache_write_tokens']} cache_r={row['cache_read_tokens']} "
            f"${row['cost_usd']:.4f}"
        )


def cmd_demo(_args: argparse.Namespace) -> int:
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
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set. A live run needs it; try `qa-pipeline demo` instead.")
        return 2
    try:
        from .llm.anthropic_client import AnthropicClient
    except RuntimeError as exc:
        print(str(exc))
        return 2

    ticket_path = Path(args.ticket)
    description = ticket_path.read_text(encoding="utf-8")
    diff = Path(args.diff).read_text(encoding="utf-8") if args.diff else ""
    product, module = _demo_sections()
    result = run_pipeline(
        AnthropicClient(),
        ticket=description,
        diff=diff,
        product_sections=product,
        module_sections=module,
    )
    _print_report(result, ticket_path.stem)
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
    parser = argparse.ArgumentParser(prog="qa-pipeline", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="run the full pipeline offline on sample responses")

    run_parser = sub.add_parser("run", help="run against a real model (needs ANTHROPIC_API_KEY)")
    run_parser.add_argument("ticket", help="path to a ticket markdown file")
    run_parser.add_argument("--diff", help="path to a diff file", default="")

    sub.add_parser("autotest", help="generate Playwright spec scaffolds from the demo cases")

    args = parser.parse_args(argv)
    handler = {"demo": cmd_demo, "run": cmd_run, "autotest": cmd_autotest}[args.command]
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
