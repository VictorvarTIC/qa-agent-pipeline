"""Pick the documentation sections worth putting in the prompt — TF-IDF with a domain boost.

Sending the whole rulebook to every agent is expensive and noisy. Instead we score each section
against the task (ticket + diff): rare terms weigh more (classic IDF), and terms from the
business vocabulary (``DOMAIN_WORDS``) weigh even more, so a section that actually discusses
refund windows beats a generic boilerplate section. Only the top-K sections go into the prompt.
"""

from __future__ import annotations

import math
import re
from collections import Counter

from ..config import DOMAIN_WORDS, Settings
from . import Section

_WORD_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _WORD_RE.findall(text.lower())


def _idf(sections: list[Section]) -> dict[str, float]:
    n = len(sections)
    doc_freq: Counter[str] = Counter()
    for section in sections:
        for term in set(tokenize(f"{section.title} {section.text}")):
            doc_freq[term] += 1
    # +1 smoothing keeps a term that appears in every section at a small positive weight.
    return {term: math.log((n + 1) / (df + 1)) + 1.0 for term, df in doc_freq.items()}


def score_section(section: Section, query_terms: set[str], idf: dict[str, float],
                  boost: float) -> float:
    section_terms = set(tokenize(f"{section.title} {section.text}"))
    total = 0.0
    for term in query_terms & section_terms:
        weight = idf.get(term, 1.0)
        if term in DOMAIN_WORDS:
            weight *= boost
        total += weight
    return total


def select(sections: list[Section], query: str,
           settings: Settings | None = None) -> list[Section]:
    """Return the top-K sections most relevant to ``query``, best first."""
    settings = settings or Settings()
    if not sections:
        return []
    idf = _idf(sections)
    query_terms = set(tokenize(query))
    ranked = sorted(
        enumerate(sections),
        key=lambda pair: (-score_section(pair[1], query_terms, idf, settings.domain_boost),
                          pair[0]),
    )
    chosen = [section for _, section in ranked[: settings.context_top_k]
              if score_section(section, query_terms, idf, settings.domain_boost) > 0]
    return chosen
