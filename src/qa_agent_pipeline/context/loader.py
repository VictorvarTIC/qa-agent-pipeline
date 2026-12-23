"""Load documentation sections from a directory of markdown files (one section per file).

Each file is one section: its stem is the ``key`` (used for product/module overrides), its first
``# heading`` is the title, and the rest is the body.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import Section

_HEADING_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)


def load_sections(directory: str | Path, source: str) -> list[Section]:
    directory = Path(directory)
    sections: list[Section] = []
    for path in sorted(directory.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        heading = _HEADING_RE.search(text)
        title = heading.group(1).strip() if heading else path.stem
        body = _HEADING_RE.sub("", text, count=1).strip()
        sections.append(Section(key=path.stem, title=title, text=body, source=source))
    return sections
