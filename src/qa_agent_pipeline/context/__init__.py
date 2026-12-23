"""Context assembly: pick the relevant docs, merge product + module rules, order for caching."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Section:
    """One documentation section. ``key`` identifies the rule topic for inheritance/overrides."""

    key: str
    title: str
    text: str
    source: str = "product"
