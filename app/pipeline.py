"""Tie it together.

centralize() reads every source and returns the knowledge base plus what only a
cross-source view can find. ask() answers one question from it, carrying
provenance and flagging when the answer is contested or stale.
"""

from __future__ import annotations

from datetime import date

from .conflict import find_conflicts_and_duplicates, find_stale
from .config import DEFAULT, Config
from .ingest import ingest_all
from .llm import Answerer, HeuristicAnswerer, SemanticConflictFinder
from .retrieve import BM25, Retriever
from .schema import Answer, Citation, KnowledgeBase
from .tokens import tokenize


def centralize(
    data_dir,
    as_of: date,
    cfg: Config = DEFAULT,
    semantic_finder: SemanticConflictFinder | None = None,
) -> KnowledgeBase:
    sources, chunks = ingest_all(data_dir)
    conflicts, duplicates = find_conflicts_and_duplicates(chunks, cfg)
    if semantic_finder is not None:
        conflicts = conflicts + semantic_finder.find(chunks)
    stale = find_stale(sources, as_of, cfg)
    return KnowledgeBase(
        sources=sources, chunks=chunks, conflicts=conflicts,
        duplicates=duplicates, stale=stale,
    )


def _conflict_for(kb: KnowledgeBase, ref: str):
    # tie the contested flag to the answer's primary evidence (the top hit), so a
    # tangential low-ranked retrieval cannot drag in an unrelated disagreement.
    for c in kb.conflicts:
        if ref in c.refs:
            return c
    return None


def ask(
    kb: KnowledgeBase,
    question: str,
    answerer: Answerer | None = None,
    retriever: Retriever | None = None,
    cfg: Config = DEFAULT,
) -> Answer:
    answerer = answerer or HeuristicAnswerer()
    retriever = retriever or BM25(kb.chunks)
    hits = retriever.search(question, cfg.top_k)
    # normalize the top score by query length so a real one-word query is not
    # abstained on just for being short (a raw BM25 sum grows with length).
    n_terms = len(set(tokenize(question))) or 1
    strength = (hits[0][1] / (n_terms ** 0.5)) if hits else 0.0
    if not hits or strength < cfg.retrieval_floor:
        return Answer(
            question=question, abstained=True,
            text="I don't know. The sources don't cover that.",
        )
    top = hits[0][1]
    kept = [(c, s) for c, s in hits if s >= cfg.citation_min_ratio * top]
    stale_ids = {s.source_id for s in kb.stale}
    citations = [
        Citation(ref=c.ref, source_id=c.source_id, heading=c.heading,
                 score=round(score, 2), stale=c.source_id in stale_ids)
        for c, score in kept
    ]
    conflict = _conflict_for(kb, hits[0][0].ref)
    answer_stale = any(c.stale for c in citations)
    text = answerer.answer(question, [c for c, _ in kept], conflict)
    return Answer(
        question=question, text=text, abstained=False,
        citations=citations, conflict=conflict, stale=answer_stale,
    )
