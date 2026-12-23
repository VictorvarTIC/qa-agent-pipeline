from qa_agent_pipeline.config import Settings
from qa_agent_pipeline.context import Section
from qa_agent_pipeline.context.caching import build_system_blocks
from qa_agent_pipeline.context.inheritance import merge
from qa_agent_pipeline.context.selector import select


def test_selector_prefers_domain_relevant_sections():
    sections = [
        Section("refunds", "Refunds", "a refund may be partial or full; window and amount rules"),
        Section("ui", "UI copy", "button colours, header, footer, layout spacing"),
    ]
    chosen = select(sections, "extend the refund window to 180 days", Settings())
    names = [s.key for s in chosen]
    assert "refunds" in names
    assert "ui" not in names  # scores zero against the query, so it is dropped


def test_selector_respects_top_k():
    sections = [Section(f"s{i}", f"Section {i}", "refund window amount") for i in range(10)]
    chosen = select(sections, "refund window", Settings(context_top_k=3))
    assert len(chosen) == 3


def test_inheritance_module_overrides_product():
    product = [Section("rounding", "Rounding", "half up", "product"),
               Section("pay", "Payments", "a payment", "product")]
    module = [Section("rounding", "Rounding", "round down", "module")]
    merged = {s.key: s for s in merge(product, module)}
    assert merged["rounding"].text == "round down"
    assert "module" in merged["rounding"].source
    assert merged["pay"].source == "product"


def test_caching_puts_stable_blocks_first():
    blocks = build_system_blocks("RULES", "FORMAT", "CONTEXT")
    assert len(blocks) == 3
    assert blocks[0]["cache_control"] == {"type": "ephemeral"}
    assert blocks[1]["cache_control"] == {"type": "ephemeral"}
    assert "cache_control" not in blocks[2]  # dynamic context is not cached
    assert len(build_system_blocks("R", "F", "")) == 2  # no context block when context is empty
