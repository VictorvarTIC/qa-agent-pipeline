"""Minimal ``.env`` loader (no third-party dependency).

Loads ``KEY=VALUE`` pairs from the project-root ``.env`` into ``os.environ`` with three rules:

1. **Project root only.** The file is read from :data:`REPO_ROOT` (where ``.env.example`` lives).
2. **The real environment wins.** A key already set in ``os.environ`` is never overwritten, so an
   exported variable (e.g. in CI) takes precedence over the file.
3. **Empty values are ignored.** ``KEY=`` sets nothing — it is treated as "not configured".

Values are never printed, logged, or returned — only the *names* of the keys applied are returned,
so a secret such as ``ANTHROPIC_API_KEY`` cannot leak through this module.
"""

from __future__ import annotations

import os
from pathlib import Path

from .paths import REPO_ROOT


def _parse(line: str) -> tuple[str, str] | None:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    if line.startswith("export "):
        line = line[len("export ") :].lstrip()
    if "=" not in line:
        return None
    key, value = line.split("=", 1)
    key = key.strip()
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    if not key:
        return None
    return key, value


def load_env(root: str | Path = REPO_ROOT) -> list[str]:
    """Apply ``<root>/.env`` to ``os.environ`` and return the names of keys actually set.

    Never returns or prints values. Missing file is fine (returns ``[]``).
    """
    path = Path(root) / ".env"
    if not path.is_file():
        return []
    applied: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        parsed = _parse(raw)
        if parsed is None:
            continue
        key, value = parsed
        if not value:  # empty value -> treat as not configured, do not set
            continue
        if key in os.environ:  # the real environment takes precedence
            continue
        os.environ[key] = value
        applied.append(key)
    return applied
