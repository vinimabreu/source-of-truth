"""Answering from the centralized base: provenance, abstention, and the flags
that make an answer safe to trust (contested, stale)."""

import json
from datetime import date
from pathlib import Path

from app.pipeline import ask, centralize

DATA = str(Path(__file__).resolve().parent.parent / "data")
TRUTH = json.loads((Path(DATA) / "truth.json").read_text())
AS_OF = date(*(int(x) for x in TRUTH["as_of"].split("-")))
KB = centralize(DATA, AS_OF)


def test_answerable_questions_are_answered_from_the_right_source():
    for case in TRUTH["answerable"]:
        a = ask(KB, case["q"])
        assert not a.abstained, case["q"]
        assert a.citations, case["q"]
        assert a.citations[0].source_id in case["sources"], case["q"]


def test_contested_flag_matches_the_planted_conflicts():
    for case in TRUTH["answerable"]:
        a = ask(KB, case["q"])
        assert (a.conflict is not None) == case["conflicted"], case["q"]


def test_a_stale_source_is_flagged_on_its_answer():
    a = ask(KB, "How long are deleted files kept?")
    assert a.stale is True
    assert a.citations[0].source_id == "policies"


def test_a_fresh_answer_is_not_flagged_stale():
    a = ask(KB, "How do I contact support?")
    assert a.stale is False


def test_it_abstains_outside_the_corpus_instead_of_guessing():
    for q in TRUTH["abstain"]:
        a = ask(KB, q)
        assert a.abstained, q
        assert "don't know" in a.text.lower()
        assert a.citations == []


def test_a_contested_answer_says_so_rather_than_picking_one():
    a = ask(KB, "What is the refund window?")
    assert a.conflict is not None
    assert "disagree" in a.text.lower()
    # both contested values appear, so the human can resolve it
    assert "14" in a.text and "30" in a.text


def test_citations_carry_provenance():
    a = ask(KB, "How much is the Team plan per user?")
    assert all("#" in c.ref for c in a.citations)
    assert a.citations[0].score > 0


if __name__ == "__main__":
    import sys
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"\n{len(fns)} passed")
    sys.exit(0)
