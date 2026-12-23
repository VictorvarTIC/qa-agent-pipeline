# Architecture

## The pipeline

```text
ticket + diff
     │
     ▼
 Clarifier ──► questions + assumptions
     │
     ▼
  Analyst  ──► test cases
     │
     ▼
 ┌─► Critic ──► findings ──► verdict computed by CODE (no BLOCKER/MAJOR = PASS)
 │     │
 │     ├── PASS ────────────► done
 │     │
 │     └── FAIL ──► Reflector reworks flagged cases ──┐
 │                                                     │
 └──────────────── next iteration ◄───────────────────┘
          (until PASS or the iteration limit; on limit, remaining findings are surfaced)
```

Each agent's reply is validated against a Pydantic schema (`models.py`). An invalid reply is
retried once with the error fed back; a second failure raises `AgentOutputError` rather than a
traceback.

## Why these choices

- **The Critic never rewrites.** Finding problems and fixing them are separate jobs done by
  separate agents. A reviewer that edits the work it reviews hides its own misses and has no
  independent check; splitting the roles keeps the Critic adversarial and the Reflector focused.
- **The verdict is code, not the model.** `verdict_is_pass()` computes PASS/FAIL from the
  findings' severities. The model may volunteer a verdict, but if it disagrees with the
  severities the code wins and the divergence is recorded. A model grading its own pass/fail is
  not a gate.
- **The score is code, not the model** (`evaluation/scorer.py`). It measures *structural
  completeness* — coverage types, preconditions, per-step expectations, boundary signals, a
  negative case — deterministically. It does not judge whether the cases are *correct*; that is
  the human's job.
- **The Reflector is skipped when the first Critic round passes** — no tokens spent reworking
  good cases.

## Context assembly

1. **Inheritance** (`context/inheritance.py`) — product-level rules plus module-level rules;
   the module overrides the product on a matching key, and the merged list records the source.
2. **Selection** (`context/selector.py`) — TF-IDF over the merged sections against the task
   (ticket + diff): rare terms weigh more, and business-vocabulary terms (`DOMAIN_WORDS`) are
   boosted, so only the top-K relevant sections enter the prompt.
3. **Caching order** (`context/caching.py`) — stable blocks (rules, output format) go first as
   cached system blocks; the task-specific context goes last, uncached. Prompt caching is a
   prefix match, so stable-first is what lets the prefix be reused. Caching only activates above
   the model's minimum cacheable prefix (model-dependent, ~512–4096 tokens).

## Feedback iterations

`pipeline/session.py` keeps the evolving case set. The Reflector returns only the cases it
changed or added; the session merges them by name, tagging each `UPD` or `NEW`, and clears the
tags at the start of each round so they reflect the latest iteration. The loop is bounded by
`max_iterations`.

## Cost

`cost/tracker.py` records token usage per agent and prices it from `config.py`. Cache-write and
cache-read tokens are counted and priced separately from fresh input, because they cost different
amounts and because the split is how you tell whether caching is helping. Prices carry a
`PRICES_CHECKED_ON` date.

## Inputs and outputs

`exporters/base.py` defines `TicketSource` and `CaseExporter`; only file-based implementations
ship (no external trackers). `exporters/playwright.py` turns cases into Playwright/TypeScript
spec scaffolds, verified in CI by `tsc --noEmit` and `playwright test --list`.

## Demo vs live

The pipeline talks to an `LLMClient`. `llm/sample.py` replays hand-authored **sample responses**
offline (no key, no network) — its token counts and costs are approximate and labelled as such.
`llm/anthropic_client.py` is the real client (optional `[live]` extra, `ANTHROPIC_API_KEY`), with
the model selectable per agent via `QA_MODEL_<AGENT>`.
