"""Filesystem anchors, resolved from the source tree (editable install / run-from-repo)."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = REPO_ROOT / "prompts"
EXAMPLES_DIR = REPO_ROOT / "examples"
PLAYWRIGHT_DIR = REPO_ROOT / "playwright"
