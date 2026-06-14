"""Tokenizing, shared by retrieval and cross-source comparison.

Lowercase, split on non-alphanumeric, drop a small stopword set, and fold
simple plurals so "refund" and "refunds" count as one word. Light on purpose:
no stemmer dependency, just enough to make short help-desk passages compare
sensibly.
"""

from __future__ import annotations

import re

_STOP = {
    "the", "a", "an", "of", "to", "is", "are", "on", "and", "or", "you", "your",
    "we", "our", "for", "at", "it", "its", "be", "as", "with", "this", "that",
    "from", "by", "will", "can", "do", "does", "yes", "any", "all", "no", "not",
}


def _singular(token: str) -> str:
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    out = []
    for raw in re.split(r"[^a-z0-9]+", text.lower()):
        if not raw or raw in _STOP:
            continue
        out.append(_singular(raw))
    return out
