"""A CaseExporter that writes test cases to a readable markdown file."""

from __future__ import annotations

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


class MarkdownCaseExporter:
    def export(self, cases: list[TestCase], dest: str | Path) -> Path:
        path = Path(dest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_markdown(cases), encoding="utf-8")
        return path
