"""Generate a Playwright/TypeScript spec scaffold from manual test cases.

The output is a data-driven spec: one ``test.fixme`` per case (an honest placeholder to be
implemented against the real app), driven by a table. It is checked two ways in CI — it must
type-check (``tsc --noEmit``) and Playwright must be able to enumerate it (``playwright test
--list``) — which is what "the generated test is valid" means here. It does not run against a
real application, because there isn't one.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..models import TestCase


def generate_spec(cases: list[TestCase], feature: str) -> str:
    rows = [
        {"name": c.name, "type": c.type.value, "priority": c.priority.value}
        for c in cases
    ]
    table = json.dumps(rows, ensure_ascii=False, indent=2)
    return f"""\
import {{ test, expect }} from '@playwright/test';

// Auto-generated scaffold from manual test cases for: {feature}
// Each entry is a `test.fixme` placeholder — implement the steps against the real app.

type Case = {{ name: string; type: string; priority: string }};

const cases: Case[] = {table};

for (const c of cases) {{
  test.fixme(`[${{c.priority}}] ${{c.name}}`, async ({{ page }}) => {{
    // TODO: implement the {{c.type}} steps for this case.
    expect(c.name.length).toBeGreaterThan(0);
  }});
}}
"""


def write_spec(cases: list[TestCase], feature: str, dest: str | Path) -> Path:
    path = Path(dest)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(generate_spec(cases, feature), encoding="utf-8")
    return path
