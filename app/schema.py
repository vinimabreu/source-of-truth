"""The shapes everything else speaks in.

A Source is one place knowledge lives (a handbook, an FAQ, an exported wiki).
A Chunk is one passage from it, carrying where it came from. Conflicts,
Duplicates and StaleSources are what centralizing many sources surfaces that
a single-corpus chatbot never sees. An Answer carries not just text but its
provenance, and whether the thing it answered from is contested or stale.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Source:
    id: str            # short stable name, e.g. "handbook"
    kind: str          # one of config.SUPPORTED_KINDS
    path: str
    version: str       # ISO date from the source manifest
    content_hash: str  # so a re-sync re-ingests only changed sources (ingest.changed_sources)


@dataclass(frozen=True)
class Chunk:
    source_id: str
    ordinal: int
    heading: str
    text: str

    @property
    def ref(self) -> str:
        return f"{self.source_id}#{self.ordinal}"


@dataclass
class Conflict:
    kind: str           # "value" (a number/price/duration differs) or "semantic"
    summary: str        # one human-readable line
    sources: list[str]  # the source ids that disagree
    refs: list[str]     # the chunk refs behind the disagreement
    values: list[str] = field(default_factory=list)  # the differing values, for "value"


@dataclass
class Duplicate:
    sources: list[str]  # the source ids that say the same thing
    refs: list[str]
    text: str


@dataclass
class StaleSource:
    source_id: str
    version: str
    age_days: int


@dataclass
class Citation:
    ref: str
    source_id: str
    heading: str
    score: float
    stale: bool


@dataclass
class Answer:
    question: str
    text: str
    abstained: bool
    citations: list[Citation] = field(default_factory=list)
    conflict: Conflict | None = None  # set when the top evidence is contested
    stale: bool = False               # set when any cited source is stale


@dataclass
class KnowledgeBase:
    """The result of centralizing every source: the merged chunks plus the
    things only a cross-source view can find."""
    sources: list[Source]
    chunks: list[Chunk]
    conflicts: list[Conflict]
    duplicates: list[Duplicate]
    stale: list[StaleSource]


@dataclass
class Brief:
    source_count: int
    chunk_count: int
    duplicate_count: int
    value_conflicts: int
    semantic_conflicts: int
    stale_sources: list[str]
    conflict_summaries: list[str]

    def as_dict(self) -> dict:
        return {
            "sources": self.source_count,
            "chunks": self.chunk_count,
            "duplicates_merged": self.duplicate_count,
            "conflicts": {
                "value": self.value_conflicts,
                "semantic": self.semantic_conflicts,
            },
            "stale_sources": self.stale_sources,
        }
