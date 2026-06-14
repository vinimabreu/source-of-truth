"""The knowledge brief: what centralizing the sources produced, built from the
same KnowledgeBase the answers come from, so the report cannot drift from the
data it describes."""

from __future__ import annotations

from .schema import Brief, KnowledgeBase


def build(kb: KnowledgeBase) -> Brief:
    value = [c for c in kb.conflicts if c.kind == "value"]
    semantic = [c for c in kb.conflicts if c.kind == "semantic"]
    return Brief(
        source_count=len(kb.sources),
        chunk_count=len(kb.chunks),
        duplicate_count=len(kb.duplicates),
        value_conflicts=len(value),
        semantic_conflicts=len(semantic),
        stale_sources=[s.source_id for s in kb.stale],
        conflict_summaries=[c.summary for c in kb.conflicts],
    )


def render_markdown(brief: Brief, kb: KnowledgeBase) -> str:
    lines = [
        "# Knowledge brief",
        "",
        f"**Sources centralized:** {brief.source_count}",
        f"**Passages indexed:** {brief.chunk_count}",
        "",
        "## Conflicts found",
    ]
    if brief.conflict_summaries:
        lines += [f"- {s}" for s in brief.conflict_summaries]
    else:
        lines.append("- none")

    lines += [
        "",
        "## Duplicates merged",
        f"- {brief.duplicate_count} passage(s) stated by more than one source",
        "",
        "## Stale sources",
    ]
    if kb.stale:
        lines += [f"- {s.source_id} (version {s.version}, {s.age_days} days old)"
                  for s in kb.stale]
    else:
        lines.append("- none")
    return "\n".join(lines)
