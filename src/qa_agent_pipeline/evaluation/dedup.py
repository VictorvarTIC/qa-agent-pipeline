"""Find near-duplicate test cases by comparing normalized names with Jaccard similarity."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..models import TestCase

_STOPWORDS = frozenset(
    {"the", "a", "an", "is", "are", "to", "for", "of", "with", "and", "on", "in"}
)
_WORD_RE = re.compile(r"[a-z0-9]+")


def _normalize(name: str) -> frozenset[str]:
    return frozenset(w for w in _WORD_RE.findall(name.lower()) if w not in _STOPWORDS)


def jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


@dataclass
class DuplicatePair:
    first: str
    second: str
    similarity: float


def find_duplicates(cases: list[TestCase], threshold: float) -> list[DuplicatePair]:
    """Return case-name pairs whose normalized-name similarity is at or above ``threshold``."""
    normalized = [(c.name, _normalize(c.name)) for c in cases]
    pairs: list[DuplicatePair] = []
    for i in range(len(normalized)):
        for j in range(i + 1, len(normalized)):
            sim = jaccard(normalized[i][1], normalized[j][1])
            if sim >= threshold:
                pairs.append(DuplicatePair(normalized[i][0], normalized[j][0], round(sim, 3)))
    return sorted(pairs, key=lambda p: -p.similarity)
