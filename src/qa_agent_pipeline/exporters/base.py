"""The source/exporter interfaces and the Ticket value object."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..models import TestCase


@dataclass
class Ticket:
    id: str
    title: str
    description: str
    diff: str = ""


class TicketSource(Protocol):
    """Loads a ticket (and its diff) by id."""

    def load(self, ticket_id: str) -> Ticket: ...


class CaseExporter(Protocol):
    """Writes a set of test cases to a destination, returning the path written."""

    def export(self, cases: list[TestCase], dest: str | Path) -> Path: ...
