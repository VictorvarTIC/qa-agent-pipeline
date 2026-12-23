"""A TicketSource backed by local files: a markdown ticket and an optional ``.diff``."""

from __future__ import annotations

import re
from pathlib import Path

from .base import Ticket

_HEADING_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)


class FileTicketSource:
    def __init__(self, tickets_dir: str | Path, diffs_dir: str | Path):
        self.tickets_dir = Path(tickets_dir)
        self.diffs_dir = Path(diffs_dir)

    def load(self, ticket_id: str) -> Ticket:
        ticket_path = self.tickets_dir / f"{ticket_id}.md"
        text = ticket_path.read_text(encoding="utf-8")
        heading = _HEADING_RE.search(text)
        title = heading.group(1).strip() if heading else ticket_id
        diff_path = self.diffs_dir / f"{ticket_id}.diff"
        diff = diff_path.read_text(encoding="utf-8") if diff_path.exists() else ""
        return Ticket(id=ticket_id, title=title, description=text, diff=diff)
