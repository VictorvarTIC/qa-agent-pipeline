"""Merge product-level and module-level rules, with the module winning on conflict.

Common product rules live once; a module (e.g. "refunds") adds its own and may override a product
rule by reusing its ``key``. The merged list records where each rule came from, so a reader can
see which rules the module changed.
"""

from __future__ import annotations

from . import Section


def merge(product: list[Section], module: list[Section]) -> list[Section]:
    """Return product rules overlaid with module rules; module overrides product on matching key."""
    module_by_key = {s.key: s for s in module}
    merged: list[Section] = []
    seen: set[str] = set()

    for section in product:
        seen.add(section.key)
        override = module_by_key.get(section.key)
        if override is not None:
            merged.append(
                Section(
                    key=override.key,
                    title=override.title,
                    text=override.text,
                    source="module (overrides product)",
                )
            )
        else:
            merged.append(section)

    for section in module:
        if section.key not in seen:
            merged.append(Section(section.key, section.title, section.text, source="module"))

    return merged
