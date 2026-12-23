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
        {
            "name": c.name,
            "type": c.type.value,
            "priority": c.priority.value,
            "preconditions": list(c.preconditions),
            "steps": [{"action": s.action, "expected": s.expected} for s in c.steps],
        }
        for c in cases
    ]
    # All case text lives inside this JSON table and is referenced as runtime variables below; it is
    # escaped by JSON (quotes, backslashes, control chars) and never interpolated into the generated
    # source at build time, so it cannot break out of a string or template literal.
    table = json.dumps(rows, ensure_ascii=False, indent=2)
    feature_comment = feature.replace("\r", " ").replace("\n", " ")
    return f"""\
import {{ test, expect }} from '@playwright/test';

// Auto-generated scaffold from manual test cases for: {feature_comment}
// Every test is a `test.fixme` placeholder — there is no application to run against yet.
// Preconditions and each step (action + expected result) are carried into `test.step` blocks for
// whoever implements these against the real app.

type Step = {{ action: string; expected: string }};
type Case = {{
  name: string;
  type: string;
  priority: string;
  preconditions: string[];
  steps: Step[];
}};

const cases: Case[] = {table};

for (const c of cases) {{
  test.fixme(`[${{c.priority}}] ${{c.name}} (${{c.type}})`, async () => {{
    if (c.preconditions.length > 0) {{
      await test.step('Preconditions', async () => {{
        for (const precondition of c.preconditions) {{
          // TODO: establish this precondition before running the steps.
          expect(precondition).toBeTruthy();
        }}
      }});
    }}
    for (const [index, s] of c.steps.entries()) {{
      await test.step(`Step ${{index + 1}}: ${{s.action}}`, async () => {{
        // TODO: perform the action, then assert the expected result.
        // Expected result is carried in `s.expected`.
        expect(s.expected).toBeTruthy();
      }});
    }}
  }});
}}
"""


def write_spec(cases: list[TestCase], feature: str, dest: str | Path) -> Path:
    path = Path(dest)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(generate_spec(cases, feature), encoding="utf-8")
    return path
