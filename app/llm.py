"""How an answer gets written, and where a model earns its keep.

The default Answerer is offline and deterministic: it surfaces the most
relevant line and, when the topic is contested, says so and shows both sides
instead of confidently picking one. Claude can be swapped in for fluent
synthesis behind the same interface. A scripted stand-in lets tests pin
behavior with no API key.

The deterministic conflict rule (conflict.py) only sees conflicts that turn on
a number. The ones that turn on meaning, same topic, contradictory sense, no
shared value, are invisible to it. SemanticConflictFinder is that second layer.
ClaudeSemanticFinder is the real implementation: it reads the same-topic
passages and proposes which contradict each other in meaning, and the pipeline
treats its output like any other conflict. ScriptedSemanticFinder is a test
double: it pins the integration contract (any finder's output becomes a
first-class conflict) with no key, it does not itself detect anything.
"""

from __future__ import annotations

import os
from typing import Protocol

from .schema import Chunk, Conflict


class Answerer(Protocol):
    def answer(self, question: str, chunks: list[Chunk], conflict: Conflict | None) -> str:
        ...


def _lead_sentence(chunk: Chunk) -> str:
    text = chunk.text.strip()
    for sep in (". ", "\n"):
        if sep in text:
            return text.split(sep)[0].strip().rstrip(".") + "."
    return text


class HeuristicAnswerer:
    """Offline, no key. Extractive, and honest when the topic is contested."""

    def answer(self, question, chunks, conflict):
        if not chunks:
            return "I don't know."
        if conflict is not None:
            return ("Your sources disagree on this, so I won't pick one for you. "
                    + conflict.summary
                    + ". Decide which source is current before relying on it.")
        return _lead_sentence(chunks[0])


class ScriptedAnswerer:
    """A fixed question -> reply map, so a test pins behavior with no model."""

    def __init__(self, replies: dict[str, str]) -> None:
        self.replies = replies

    def answer(self, question, chunks, conflict):
        return self.replies.get(question, "")


class ClaudeAnswerer:
    """Fluent grounded synthesis. Lazy import, clean error without a key."""

    def __init__(self, model: str = "claude-sonnet-4-6") -> None:
        self.model = model

    def answer(self, question, chunks, conflict):
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError(
                "ClaudeAnswerer needs ANTHROPIC_API_KEY. Use HeuristicAnswerer "
                "for the offline path."
            )
        try:
            import anthropic
        except ImportError as e:
            raise RuntimeError("pip install anthropic to use ClaudeAnswerer") from e
        context = "\n\n".join(f"[{c.ref}] {c.heading}: {c.text}" for c in chunks)
        note = f"\nNote: these sources conflict, {conflict.summary}." if conflict else ""
        client = anthropic.Anthropic(api_key=key)
        msg = client.messages.create(
            model=self.model, max_tokens=400,
            messages=[{"role": "user", "content": (
                "Answer the question using only the sources below. Cite by [ref]. "
                "If they conflict, say so and show both. If the answer is not there, "
                f"say you don't know.{note}\n\n{context}\n\nQuestion: {question}"
            )}],
        )
        return msg.content[0].text


class SemanticConflictFinder(Protocol):
    def find(self, chunks: list[Chunk]) -> list[Conflict]:
        ...


class ScriptedSemanticFinder:
    """A test double, not a detector. It returns whatever conflicts it was
    constructed with and ignores the chunks, so a test can pin the integration
    contract (the pipeline ingests a finder's output as first-class conflicts)
    with no API key. Real detection is ClaudeSemanticFinder's job."""

    def __init__(self, conflicts: list[Conflict]) -> None:
        self._conflicts = conflicts

    def find(self, chunks):
        return self._conflicts


class ClaudeSemanticFinder:
    """The real semantic layer: a model reads the same-topic cross-source pairs
    and proposes which contradict each other in meaning, including the ones with
    no number for the rule to compare. Lazy import, clean error without a key."""

    def __init__(self, model: str = "claude-sonnet-4-6", cfg=None) -> None:
        from .config import DEFAULT
        self.model = model
        self.cfg = cfg or DEFAULT

    def find(self, chunks):
        from itertools import combinations

        from .conflict import similarity

        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError(
                "ClaudeSemanticFinder needs ANTHROPIC_API_KEY. Use "
                "ScriptedSemanticFinder for the offline tests."
            )
        try:
            import anthropic
        except ImportError as e:
            raise RuntimeError("pip install anthropic to use ClaudeSemanticFinder") from e
        pairs = [
            (a, b) for a, b in combinations(chunks, 2)
            if a.source_id != b.source_id and similarity(a, b) >= self.cfg.same_topic_threshold
        ]
        if not pairs:
            return []
        listing = "\n".join(
            f"{i}: [{a.ref}] {a.text}  ||  [{b.ref}] {b.text}"
            for i, (a, b) in enumerate(pairs)
        )
        client = anthropic.Anthropic(api_key=key)
        msg = client.messages.create(
            model=self.model, max_tokens=500,
            messages=[{"role": "user", "content": (
                "Each numbered line is a pair of passages from two sources on the same topic. "
                "Reply with the line numbers (comma-separated, or 'none') of the pairs that "
                "CONTRADICT each other in meaning. Ignore pairs that merely repeat or "
                f"complement each other.\n\n{listing}"
            )}],
        )
        picked = {int(t) for t in msg.content[0].text.replace(",", " ").split()
                  if t.isdigit() and int(t) < len(pairs)}
        out = []
        for i in sorted(picked):
            a, b = pairs[i]
            out.append(Conflict(
                kind="semantic",
                summary=f"{a.source_id} and {b.source_id} disagree in meaning on '{a.heading.lower()}'",
                sources=sorted({a.source_id, b.source_id}), refs=[a.ref, b.ref]))
        return out
