"""Assemble system blocks so prompt caching can work.

Prompt caching is a prefix match: stable content must come first, volatile content last, or every
request re-pays for the whole prefix. So the agent's fixed rules and output format go in cached
blocks at the front; the task-specific selected context goes in an uncached block at the end.

Caching only kicks in above the model's minimum cacheable prefix (``MIN_CACHEABLE_PREFIX_TOKENS``,
model-dependent); below that these blocks simply aren't cached — placement still does no harm.
"""

from __future__ import annotations

from . import Section


def render_sections(sections: list[Section]) -> str:
    """Render selected/merged sections into a single text block for the prompt."""
    parts = []
    for s in sections:
        parts.append(f"## {s.title}  [{s.source}]\n{s.text.strip()}")
    return "\n\n".join(parts)


def build_system_blocks(rules: str, output_format: str, context_text: str) -> list[dict]:
    """Stable blocks (cached) first, dynamic context (uncached) last."""
    blocks: list[dict] = [
        {"type": "text", "text": rules, "cache_control": {"type": "ephemeral"}},
        {"type": "text", "text": output_format, "cache_control": {"type": "ephemeral"}},
    ]
    if context_text.strip():
        blocks.append({"type": "text", "text": context_text})
    return blocks
