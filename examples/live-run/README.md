# Live run — refund-window

A real end-to-end run of the pipeline, kept as evidence. The two case files in this folder
(`refund-window.md`, `refund-window.json`) are the pipeline's output, copied here **unedited**.

## Run metadata

| Field | Value |
|---|---|
| **Date** | 2026-12-23 |
| **Backend** | `claude-code` (Claude Code CLI `claude -p`, on a Claude subscription — no `ANTHROPIC_API_KEY`) |
| **Models** | clarifier `claude-haiku-5-5`; analyst / critic / reflector `claude-opus-5-6` |
| **Commit** | `4236f46` (the `--system-prompt-file` + `--json-schema` fix; pipeline behaviour unchanged through `2276544`) |
| **Input** | `examples/tickets/refund-window.md` + `examples/diffs/refund-window.diff` |
| **Verdict** | **PASS** (2 iterations; the Critic's first round found issues, the Reflector reworked, the second round passed) |
| **Structural score** | **93/100** (`type_coverage 30 · preconditions 20 · step_expectations 25 · boundary_signals 8 · negative_present 10`) |
| **Cases produced** | 15 |
| **Estimated cost** | **≈ $0.58** — an estimate at API list prices, **not a charge**: a subscription run is not billed per token |

**Model output is unedited.** The case files are exactly what the pipeline wrote; the findings below
are a human review of that output, recorded separately — the output itself was not changed to match them.

## Human review findings

Issues a human reviewer found in the generated cases (the model was not corrected):

- Amounts are written as `"10000 EUR"` in several cases where **10000 minor units** are meant; this
  can be misread as ten thousand euros when seeding data.
- The mid-day case ("Request refunds around the 181 × 24h mark…") **omits the fractional-day rule**
  that another case ("…last second of day 180 and first second of day 181") does mention.
- That same mid-day case has **conditional expected results** (they depend on how `days_between`
  counts time) and is **blocked until the day-counting rule is confirmed** with the team.
- The **structural scorer recognised only 4 of the 8 boundary cases**: it matches boundary
  *keywords* (`boundary`, `limit`, `0`, …) and does not treat bare `"179 days"` / `"181 days"` as
  boundary probes, so two genuine boundary cases score as if they were not. See the scorer
  limitation in the top-level README.
- The DemoPay docs count **rejected** refunds towards the refund limit; the model **silently
  assumed they do not**.

## What it did well

- Surfaced the **day-counting ambiguity** (whole days vs 24-hour periods vs fractional; UTC vs
  merchant timezone) as explicit open questions and assumptions, rather than guessing silently.
- Covered the **old 90 / 91-day boundary** to prove the previous cutoff no longer has any effect.
- Recognised that an **earlier refund does not restart the window** — the window is measured from
  the payment, not from the last refund.

## Docs correction after this run

This run predates a fix to the example docs: `examples/docs/demopay/module_refunds/refunds.md` was
later corrected so the refund-limit sum **excludes both `failed` and `rejected` refunds** (it
previously said only "non-failed", which counted rejected refunds towards the limit). After that
correction the model's silent assumption in the fifth finding above is the right behaviour — the
remaining gap is that the model did not **state** the assumption. The case files here are left as
they were generated, against the pre-correction docs.
