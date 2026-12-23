"""A CaseExporter that writes test cases to disk as Markdown and JSON.

Both formats carry the *full* case: preconditions, every step with its action and expected result,
and the overall expected result — so the saved artifact is complete, not a summary.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..models import Change, TestCase


def _tag(case: TestCase) -> str:
    return f" [{case.change.value}]" if case.change is not Change.NONE else ""


def render_markdown(cases: list[TestCase]) -> str:
    lines: list[str] = ["# Test cases", ""]
    for case in cases:
        lines.append(f"## {case.name}{_tag(case)}")
        lines.append(f"**Type:** {case.type.value} · **Priority:** {case.priority.value}")
        if case.preconditions:
            lines.append("\n**Preconditions:**")
            lines += [f"- {p}" for p in case.preconditions]
        if case.steps:
            lines.append("\n**Steps:**")
            for i, step in enumerate(case.steps, 1):
                lines.append(f"{i}. {step.action} — *Expected:* {step.expected}")
        if case.expected_result:
            lines.append(f"\n**Expected result:** {case.expected_result}")
        lines.append("")
    return "\n".join(lines)


def render_json(cases: list[TestCase]) -> str:
    """Full cases as pretty JSON (preconditions, steps with action+expected, expected_result)."""
    payload = {"test_cases": [c.model_dump(mode="json") for c in cases]}
    return json.dumps(payload, ensure_ascii=False, indent=2)


class MarkdownCaseExporter:
    def export(self, cases: list[TestCase], dest: str | Path) -> Path:
        path = Path(dest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_markdown(cases), encoding="utf-8")
        return path


def save_cases(cases: list[TestCase], out_dir: str | Path, stem: str) -> list[Path]:
    """Write ``<stem>.md`` and ``<stem>.json`` into ``out_dir``; return the two paths."""
    directory = Path(out_dir)
    directory.mkdir(parents=True, exist_ok=True)
    md_path = directory / f"{stem}.md"
    json_path = directory / f"{stem}.json"
    md_path.write_text(render_markdown(cases), encoding="utf-8")
    json_path.write_text(render_json(cases), encoding="utf-8")
    return [md_path, json_path]
