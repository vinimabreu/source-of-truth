"""What a single-source chatbot can never tell you: where your sources
disagree, where they only repeat each other, and which ones are stale.

For every pair of chunks from DIFFERENT sources, measure how much they are
about the same thing (token overlap). If they are close enough and share a fact
type with NO value in common, that is a disagreement. If they are nearly the
same words with no disagreement, that is a duplicate. Two sources sharing a
value (even amid other text) are agreeing, which needs no flag. Disagreeing
chunks are then clustered, so one contested topic is one conflict even when
three or more sources weigh in.

This is on purpose a value-level rule. A conflict that turns on meaning rather
than a number ("available everywhere" versus "not in the EU") shares no value
for the rule to compare, so the rule cannot see it. That gap is where the model
layer comes in (see llm.SemanticConflictFinder), and the README is explicit
that the lexical thresholds here are tuned to this corpus's vocabulary.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from itertools import combinations

from .config import DEFAULT, Config
from .facts import facts
from .schema import Chunk, Conflict, Duplicate, Source, StaleSource
from .tokens import tokenize


def similarity(a: Chunk, b: Chunk) -> float:
    """Cosine-style overlap of the two chunks' token sets, in [0, 1]."""
    ta = set(tokenize(a.heading + " " + a.text))
    tb = set(tokenize(b.heading + " " + b.text))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / ((len(ta) * len(tb)) ** 0.5)


def _disagreement(a: Chunk, b: Chunk) -> tuple[str, list[str]] | None:
    """A genuine disagreement is a shared fact kind with no value in common.
    Sharing a value (even alongside extra ones) is agreement, not a conflict."""
    fa, fb = facts(a.text), facts(b.text)
    for kind in sorted(fa.keys() & fb.keys()):
        if not (fa[kind] & fb[kind]):
            return kind, sorted(fa[kind] | fb[kind])
    return None


class _Union:
    """Tiny union-find, to cluster chunks that disagree on the same topic."""

    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        self.parent[self.find(b)] = self.find(a)


def find_conflicts_and_duplicates(
    chunks: list[Chunk], cfg: Config = DEFAULT
) -> tuple[list[Conflict], list[Duplicate]]:
    by_ref = {c.ref: c for c in chunks}
    edges: list[tuple[str, str, str, list[str]]] = []
    duplicates: list[Duplicate] = []

    for a, b in combinations(chunks, 2):
        if a.source_id == b.source_id:
            continue
        sim = similarity(a, b)
        if sim < cfg.same_topic_threshold:
            continue
        disagree = _disagreement(a, b)
        if disagree:
            kind, values = disagree
            edges.append((a.ref, b.ref, kind, values))
        elif sim >= cfg.duplicate_threshold:
            duplicates.append(Duplicate(
                sources=sorted({a.source_id, b.source_id}),
                refs=[a.ref, b.ref], text=a.text))

    # cluster disagreeing chunks so a topic contested by N sources is one
    # Conflict, not C(N, 2) near-identical records.
    uf = _Union()
    for ra, rb, _k, _v in edges:
        uf.union(ra, rb)
    clusters: dict[str, dict] = defaultdict(
        lambda: {"refs": set(), "kinds": set(), "values": set()})
    for ra, rb, kind, values in edges:
        c = clusters[uf.find(ra)]
        c["refs"].update((ra, rb))
        c["kinds"].add(kind)
        c["values"].update(values)

    conflicts: list[Conflict] = []
    for c in clusters.values():
        refs = sorted(c["refs"])
        sources = sorted({by_ref[r].source_id for r in refs})
        topic = min((by_ref[r].heading for r in refs), key=len).lower()
        kind = "/".join(sorted(c["kinds"]))
        values = sorted(c["values"])
        conflicts.append(Conflict(
            kind="value",
            summary=f"{', '.join(sources)} disagree on '{topic}' ({kind}: {', '.join(values)})",
            sources=sources, refs=refs, values=values))
    conflicts.sort(key=lambda c: c.refs)
    return conflicts, duplicates


def _age_days(version: str, as_of: date) -> int | None:
    try:
        return (as_of - date.fromisoformat(version)).days
    except ValueError:
        return None  # a malformed version date is skipped, not crashed on


def find_stale(sources: list[Source], as_of: date, cfg: Config = DEFAULT) -> list[StaleSource]:
    out = []
    for s in sources:
        age = _age_days(s.version, as_of)
        if age is not None and age > cfg.freshness_days:
            out.append(StaleSource(source_id=s.id, version=s.version, age_days=age))
    return out
