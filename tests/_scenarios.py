"""Helpers to build scripted agent responses for the pipeline tests."""

from __future__ import annotations

import json


def case(name: str, ctype: str = "functional", priority: str = "P1") -> dict:
    return {
        "name": name,
        "type": ctype,
        "priority": priority,
        "preconditions": ["ready"],
        "steps": [{"action": "do the thing", "expected": "HTTP 200"}],
        "expected_result": "ok",
        "tags": ["demo"],
    }


def clarifier(assumptions: list[str] | None = None) -> str:
    return json.dumps({"questions": [], "assumptions": assumptions or ["proceed"]})


def analyst(cases: list[dict]) -> str:
    return json.dumps({"test_cases": cases})


def critic(findings: list[dict], verdict: str = "FAIL") -> str:
    return json.dumps({"findings": findings, "model_verdict": verdict})


def reflector(cases: list[dict]) -> str:
    return json.dumps({"test_cases": cases})


def finding(case_name: str, severity: str, problem: str = "gap") -> dict:
    return {"case_name": case_name, "severity": severity, "problem": problem, "suggestion": ""}
