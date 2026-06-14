"""Tunable numbers and the source kinds we ingest, in one place.

The thresholds here were measured against the bundled corpus (the README shows
the numbers), not guessed. Point the pipeline at your own sources and you retune
these once, against your own measured scores.
"""

from __future__ import annotations

from dataclasses import dataclass

SUPPORTED_KINDS = ("markdown", "faq", "text", "html")


@dataclass(frozen=True)
class Config:
    # retrieval. The abstention floor is applied to a LENGTH-NORMALIZED score
    # (top BM25 score divided by sqrt of the number of query terms), because a
    # raw BM25 sum grows with query length and would falsely abstain on a real
    # one-word query. Measured on the corpus: real queries normalize to 2.16
    # (the terse "retention") and up, an off-topic "stock price" to 1.35, so the
    # floor sits at 1.9. This is the cheap first layer; lexically-close-but-
    # unanswerable cases are the model layer's job (the same two-layer idea as
    # rag-chat). Retune per corpus.
    top_k: int = 4
    retrieval_floor: float = 1.9

    # cross-source comparison. Real same-topic pairs score 0.41 to 1.0; the
    # next pair down is below 0.20, so 0.35 separates them cleanly.
    same_topic_threshold: float = 0.35
    # near-verbatim repetition. The one real duplicate scores 1.0, the closest
    # false candidate (two sources agreeing on SSO) scores 0.60, so 0.75 splits
    # them with margin.
    duplicate_threshold: float = 0.75

    # only cite a hit within this fraction of the top score, so a low-relevance
    # tail hit is not shown as a source it did not really contribute
    citation_min_ratio: float = 0.5

    # a source whose version date is older than this many days is stale
    freshness_days: int = 365


DEFAULT = Config()
