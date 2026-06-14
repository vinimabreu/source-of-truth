"""A small BM25 retriever over the chunks. Pure Python, no embeddings, no key.

It returns the top passages for a query with their score, so the pipeline can
both answer and decide whether it should answer at all. Behind the Retriever
interface, so an embedding-based retriever swaps in without touching the rest.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Protocol

from .schema import Chunk
from .tokens import tokenize


class Retriever(Protocol):
    def search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        ...


class BM25:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = list(chunks)
        self.docs = [tokenize(c.heading + " " + c.text) for c in self.chunks]
        self.k1, self.b = k1, b
        self.n = len(self.docs) or 1
        self.avgdl = (sum(len(d) for d in self.docs) / self.n) or 1.0
        self.tf = [Counter(d) for d in self.docs]
        df: Counter = Counter()
        for d in self.docs:
            for term in set(d):
                df[term] += 1
        self.idf = {
            t: math.log(1 + (self.n - c + 0.5) / (c + 0.5)) for t, c in df.items()
        }

    def search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        # distinct terms only: BM25 scores a term once per document, so a
        # repeated query word must not multiply its contribution.
        q = set(tokenize(query))
        scored: list[tuple[Chunk, float]] = []
        for i, chunk in enumerate(self.chunks):
            dl = len(self.docs[i]) or 1
            score = 0.0
            for term in q:
                f = self.tf[i].get(term, 0)
                if not f:
                    continue
                idf = self.idf.get(term, 0.0)
                denom = f + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
                score += idf * (f * (self.k1 + 1)) / denom
            if score > 0:
                scored.append((chunk, score))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:k]
