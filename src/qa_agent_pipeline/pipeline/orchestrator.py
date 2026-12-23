"""The pipeline: Clarifier -> Analyst -> (Critic -> Reflector)* until PASS or the iteration limit.

Design points worth calling out:

* **The verdict is computed by code, not the model.** PASS means the Critic reported no BLOCKER
  and no MAJOR finding. The Critic may also volunteer a ``model_verdict``; if it disagrees with
  what the severities imply, we trust the findings and record the divergence.
* **The Critic runs again after every Reflector pass.** The loop stops only when a Critic round
  passes, or the iteration limit is hit — in which case the remaining findings are surfaced
  explicitly rather than silently dropped.
* **The Reflector is skipped entirely when the first Critic round already passes** — no tokens
  spent reworking cases that are already good.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from ..agents.base import Agent
from ..config import Settings
from ..context import Section
from ..context.caching import render_sections
from ..context.inheritance import merge
from ..context.selector import select
from ..cost.tracker import CostTracker
from ..evaluation.dedup import DuplicatePair, find_duplicates
from ..evaluation.scorer import score
from ..llm.base import LLMClient
from ..models import (
    AnalystOutput,
    ClarifierOutput,
    CriticOutput,
    Finding,
    ReflectorOutput,
    Severity,
    TestCase,
)
from ..safety import wrap_untrusted
from .session import PipelineSession


@dataclass
class PipelineResult:
    cases: list[TestCase]
    questions: list[str]
    assumptions: list[str]
    verdict: str
    iterations: int
    exhausted: bool
    findings: list[Finding]
    remaining_findings: list[Finding]
    divergence: list[str]
    score: dict
    duplicates: list[DuplicatePair]
    cost: dict = field(default_factory=dict)


def verdict_is_pass(findings: list[Finding]) -> bool:
    """PASS iff no BLOCKER and no MAJOR finding (MINOR findings are allowed)."""
    return not any(f.severity in (Severity.BLOCKER, Severity.MAJOR) for f in findings)


def _cases_json(cases: list[TestCase]) -> str:
    return json.dumps([c.model_dump(mode="json") for c in cases], ensure_ascii=False, indent=2)


def _data_block(ticket: str, diff: str) -> str:
    return wrap_untrusted("ticket", ticket) + "\n\n" + wrap_untrusted("diff", diff)


def run_pipeline(
    client: LLMClient,
    *,
    ticket: str,
    diff: str,
    product_sections: list[Section],
    module_sections: list[Section],
    settings: Settings | None = None,
    cost_tracker: CostTracker | None = None,
) -> PipelineResult:
    settings = settings or Settings()
    cost = cost_tracker or CostTracker(
        approximate=getattr(client, "approximate", False),
        note=getattr(client, "cost_note", ""),
    )

    # Context: merge product + module rules (module wins), then keep only the relevant sections.
    merged = merge(product_sections, module_sections)
    context_text = render_sections(select(merged, f"{ticket}\n{diff}", settings))
    data = _data_block(ticket, diff)

    clarifier = Agent.create("clarifier", ClarifierOutput)
    analyst = Agent.create("analyst", AnalystOutput)
    critic = Agent.create("critic", CriticOutput)
    reflector = Agent.create("reflector", ReflectorOutput)

    clar: ClarifierOutput = clarifier.run(
        client,
        user_message="Review the ticket and diff below.\n\n" + data,
        context_text=context_text,
        cost_tracker=cost,
        settings=settings,
    )

    analyst_out: AnalystOutput = analyst.run(
        client,
        user_message=(
            "Design test cases for the ticket and diff below.\n"
            "Proceed under these assumptions:\n- " + "\n- ".join(clar.assumptions or ["none"])
            + "\n\n" + data
        ),
        context_text=context_text,
        cost_tracker=cost,
        settings=settings,
    )

    session = PipelineSession(cases=list(analyst_out.test_cases))

    iterations = 0
    exhausted = False
    divergence: list[str] = []
    findings: list[Finding] = []
    remaining: list[Finding] = []
    verdict = "PASS"

    while True:
        iterations += 1
        critic_out: CriticOutput = critic.run(
            client,
            user_message=(
                "Review these test cases against the ticket and diff. Report findings only; "
                "do not rewrite the cases.\n\nTest cases:\n"
                + _cases_json(session.cases)
                + "\n\n"
                + data
            ),
            context_text=context_text,
            cost_tracker=cost,
            settings=settings,
        )
        findings = critic_out.findings
        is_pass = verdict_is_pass(findings)

        if critic_out.model_verdict:
            model_pass = critic_out.model_verdict.strip().upper() == "PASS"
            if model_pass != is_pass:
                divergence.append(
                    f"iteration {iterations}: model said {critic_out.model_verdict!r}, "
                    f"code computed {'PASS' if is_pass else 'FAIL'} from the findings"
                )

        if is_pass:
            verdict = "PASS"
            break

        if iterations >= settings.max_iterations:
            verdict = "FAIL"
            exhausted = True
            remaining = [f for f in findings if f.severity in (Severity.BLOCKER, Severity.MAJOR)]
            break

        reflector_out: ReflectorOutput = reflector.run(
            client,
            user_message=(
                "Rework only the flagged cases to resolve the BLOCKER and MAJOR findings. "
                "Return the changed and any new cases.\n\nFindings:\n"
                + json.dumps([f.model_dump(mode="json") for f in findings], indent=2)
                + "\n\nCurrent cases:\n"
                + _cases_json(session.cases)
                + "\n\n"
                + data
            ),
            context_text=context_text,
            cost_tracker=cost,
            settings=settings,
        )
        session.apply_reflection(reflector_out.test_cases)

    return PipelineResult(
        cases=session.cases,
        questions=clar.questions,
        assumptions=clar.assumptions,
        verdict=verdict,
        iterations=iterations,
        exhausted=exhausted,
        findings=findings,
        remaining_findings=remaining,
        divergence=divergence,
        score=score(session.cases),
        duplicates=find_duplicates(session.cases, settings.dedup_threshold),
        cost=cost.report(),
    )
