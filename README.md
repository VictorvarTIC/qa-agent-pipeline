# qa-agent-pipeline

A multi-agent pipeline that turns a ticket and its diff into reviewed manual test cases: a
**Clarifier → Analyst → Critic → Reflector** chain designs the cases, critiques them, and reworks
them until a code-computed verdict passes — then scores structural coverage and estimates cost. It
runs fully offline on hand-written **sample responses**, so you can try the whole flow with no API key.

![tests](https://github.com/VictorvarTIC/qa-agent-pipeline/actions/workflows/tests.yml/badge.svg)
· MIT licensed · Python 3.11+

> **Demo domain:** a fictional payment service, **DemoPay** (payments and refunds). All rules,
> tickets and data here are invented.

## Pipeline

```mermaid
flowchart TD
    T[ticket + diff] --> C[Clarifier<br/>questions + assumptions]
    C --> A[Analyst<br/>test cases]
    A --> K[Critic<br/>findings only]
    K -->|verdict by code:<br/>no BLOCKER/MAJOR| D[done]
    K -->|FAIL| R[Reflector<br/>reworks flagged cases]
    R --> K
    K -.->|iteration limit| REM[surface remaining findings]
```

## Try it (no API key)

```bash
pip install -e ".[dev]"
qa-pipeline demo
```

Real output (trimmed):

```text
Verdict: PASS  (iterations: 2)
Structural score: 92/100  {'type_coverage': 22, 'preconditions': 20, 'step_expectations': 25,
                           'boundary_signals': 15, 'negative_present': 10}

Final test cases:
  - [P1] Refund accepted 120 days after payment (functional)
  - [P1] Refund accepted exactly 180 days after payment (boundary)
  - [P2] Refund currency must match payment currency (negative)
  - [P1] Refund rejected 181 days after payment (boundary) [NEW]
  - [P2] Over-refund still blocked after window change (negative) [NEW]

Verdict divergence (code trusted over the model):
  - iteration 1: model said 'PASS', code computed FAIL from the findings

Estimated cost: $0.1324  (approximate - sample responses)
  - clarifier  claude-haiku-5-5   in=1400 out=170 cache_w=0 cache_r=0 $0.0002
  - analyst    claude-opus-5-6    in=3200 out=900 cache_w=2600 cache_r=0 $0.0438
  - critic     claude-opus-5-6    in=3800 out=120 cache_w=0 cache_r=2500 $0.0181
```

Save the full cases (preconditions, steps, expected results) as Markdown + JSON with `--out`:

```bash
qa-pipeline demo --out outputs   # run always saves; defaults to outputs/
```

## Backends

`qa-pipeline run` has two model backends (default `api`); the `ANTHROPIC_API_KEY` check applies only
to `api`:

- **`api`** — the official Anthropic SDK, authenticated with `ANTHROPIC_API_KEY` (the `[live]`
  extra). **Not exercised live here** (no key); its code path is covered by unit tests only.
- **`claude-code`** — runs each agent through the Claude Code CLI (`claude -p`), so a run uses a
  **Claude subscription** instead of an API key. The call is isolated: the default system prompt is
  replaced (no CLAUDE.md / memory / env), settings and hooks are off (`--setting-sources ""`), MCP
  is off (`--strict-mcp-config`), no tools are granted, it runs from an empty temp dir, and
  `ANTHROPIC_API_KEY` is stripped from the child environment. **Verified live** against a
  subscription: the invocation, isolation, auth and JSON parsing work. Cost shown for this backend
  is an **estimate at API prices, not a charge**.

```bash
# api backend (default): needs ANTHROPIC_API_KEY and the [live] extra
pip install -e ".[live]"
qa-pipeline run examples/tickets/refund-window.md --diff examples/diffs/refund-window.diff

# claude-code backend: uses a Claude subscription, no API key
qa-pipeline run examples/tickets/refund-window.md \
  --diff examples/diffs/refund-window.diff --backend claude-code --out outputs
```

> **Known limitation, surfaced by a live run:** through `claude -p` there is no API-side
> structured-output enforcement, and the live model does not reliably emit the strict case schema
> from the prompt alone — so an end-to-end run can end at the Analyst with a *clean* validation
> error (the designed behaviour) instead of producing cases. Hardening schema adherence (tolerant
> parsing, or structured outputs on the `api` backend) is follow-up work.

## Key decisions

- **The Critic never rewrites.** Finding problems and fixing them are separate jobs done by
  separate agents. A reviewer that edits the work it reviews hides its own misses; keeping the
  Critic to findings-only and the Reflector to fixes keeps the review independent.
- **The verdict is computed by code, not the model.** PASS means *no BLOCKER and no MAJOR
  finding*. If the model's own verdict disagrees with its findings' severities, the code wins and
  the divergence is recorded (see the demo output above). A model grading its own pass/fail is not
  a gate.
- **The score is plain code.** It measures **structural completeness** — coverage types,
  preconditions, per-step expected results, boundary signals, a negative case — deterministically,
  with no LLM in the loop.
- **Context is selected, not dumped.** TF-IDF over the documentation with a boost for
  business-domain terms puts only the relevant sections in the prompt; product and module rules are
  merged with the module overriding on conflict; stable blocks are ordered first so prompt caching
  can reuse them.

More detail: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Honest limitations

- The demo runs on **hand-written sample responses**, not a live model, so its token counts and
  costs are **approximate** (and labelled as such).
- The 0–100 score measures **structural completeness, not correctness**. A human reviews the cases
  — the pipeline does the legwork and is explicit about what it did not verify.
- Untrusted ticket/diff text is isolated in a data block and any attempt to close that block is
  escaped. This is **defense in depth, not a guarantee** against prompt injection; what the tests
  assert is the code behavior (the block is applied and tags are escaped), not that a model will
  always obey.
- Generated Playwright specs are **scaffolds** (`test.fixme`) verified by `tsc --noEmit` and
  `playwright test --list`. They do not run against a real application, because there isn't one.

## Checks

```bash
ruff check .          # lint
pytest -q             # tests (no network, no key)
qa-pipeline demo      # full offline run
qa-pipeline autotest  # generate Playwright scaffolds -> playwright/generated/
```

Node side (also run in CI):

```bash
cd playwright && npm install && npm run typecheck && npx playwright test --list
```

## Layout

```text
src/qa_agent_pipeline/   agents, pipeline, context (select/inherit/cache), evaluation, cost,
                         exporters (file-based TicketSource/CaseExporter), llm, cli
prompts/                 the four agent prompts
examples/                DemoPay docs, the refund-window ticket + diff, sample responses
playwright/              generated spec scaffolds + tsconfig/config
tests/                   pytest suite
docs/ARCHITECTURE.md     how it works and why
```
