"""The cross-source view, scored against the planted truth: the conflicts and
duplicates the rule must find, the ones it must NOT invent, and the semantic
conflict it cannot see on its own."""

import json
from datetime import date
from pathlib import Path

from app.conflict import find_conflicts_and_duplicates, find_stale
from app.ingest import ingest_all
from app.pipeline import centralize
from app.llm import ScriptedSemanticFinder
from app.schema import Chunk, Conflict

DATA = str(Path(__file__).resolve().parent.parent / "data")
TRUTH = json.loads((Path(DATA) / "truth.json").read_text())
AS_OF = date(*(int(x) for x in TRUTH["as_of"].split("-")))
SOURCES, CHUNKS = ingest_all(DATA)
CONFLICTS, DUPLICATES = find_conflicts_and_duplicates(CHUNKS)


def test_both_planted_value_conflicts_are_found():
    found = {tuple(c.sources): set(c.values) for c in CONFLICTS}
    for planted in TRUTH["value_conflicts"]:
        key = tuple(sorted(planted["sources"]))
        assert key in found, f"missed conflict between {planted['sources']}"
        assert found[key] == set(planted["values"])


def test_the_rule_does_not_invent_conflicts():
    # exactly the two planted value conflicts, nothing more. SSO (two sources
    # agreeing) and data-export (a duplicate) must not be flagged as conflicts.
    assert len(CONFLICTS) == len(TRUTH["value_conflicts"]) == 2
    assert all(c.kind == "value" for c in CONFLICTS)


def test_the_duplicate_is_merged_not_called_a_conflict():
    assert len(DUPLICATES) == 1
    assert DUPLICATES[0].sources == sorted(TRUTH["duplicates"][0]["sources"])


def test_the_semantic_conflict_is_invisible_to_the_numeric_rule():
    # the EU-availability conflict lives in handbook#2 ("Supported regions") and
    # faq#2 ("available in the EU"). It shares no number, so the rule cannot see
    # it. This is the measured gap, not a bug. (Checked by chunk ref, since the
    # refund conflict happens to involve the same two sources.)
    rule_refs = {r for c in CONFLICTS for r in c.refs}
    assert "handbook#2" not in rule_refs
    assert "faq#2" not in rule_refs


def test_sources_that_agree_on_a_value_are_not_flagged():
    # same topic, same number is agreement, not a conflict. Exercises the
    # shared-value branch the bundled corpus does not reach (every planted
    # same-topic pair either disagrees or carries no fact).
    a = Chunk(source_id="a", ordinal=0, heading="Free trial",
              text="The free trial gives you 14 days before billing.")
    b = Chunk(source_id="b", ordinal=0, heading="Free trial",
              text="Your free trial runs for 14 days, then payment starts.")
    conflicts, _ = find_conflicts_and_duplicates([a, b])
    assert conflicts == []


def test_three_sources_on_one_topic_make_one_conflict_not_three():
    # N sources disagreeing is one contested topic, not C(N, 2) records.
    def mk(s, t):
        return Chunk(source_id=s, ordinal=0, heading="Refund window", text=t)
    chunks = [mk("a", "Refunds within 30 days of purchase."),
              mk("b", "Refunds within 14 days of purchase."),
              mk("c", "Refunds within 60 days of purchase.")]
    conflicts, _ = find_conflicts_and_duplicates(chunks)
    assert len(conflicts) == 1
    assert sorted(conflicts[0].sources) == ["a", "b", "c"]
    assert set(conflicts[0].values) == {"30", "14", "60"}


def test_the_pipeline_ingests_a_semantic_finders_output_as_a_conflict():
    # this pins the integration CONTRACT, not detection: a finder's output (here
    # a scripted stand-in for the EU conflict the rule cannot see) becomes a
    # first-class conflict alongside the value conflicts. Real detection is
    # ClaudeSemanticFinder, which reads the chunks and needs a key.
    eu = Conflict(kind="semantic",
                  summary="handbook and faq disagree on availability in the EU",
                  sources=["faq", "handbook"], refs=["handbook#2", "faq#2"])
    kb = centralize(DATA, AS_OF, semantic_finder=ScriptedSemanticFinder([eu]))
    semantic = [c for c in kb.conflicts if c.kind == "semantic"]
    assert len(semantic) == 1 and sorted(semantic[0].sources) == ["faq", "handbook"]
    # and the value conflicts are still there, so the layers add, not replace
    assert len([c for c in kb.conflicts if c.kind == "value"]) == 2


def test_only_the_old_source_is_stale():
    stale = find_stale(SOURCES, AS_OF)
    assert [s.source_id for s in stale] == TRUTH["stale_sources"]
    assert stale[0].age_days > 365


if __name__ == "__main__":
    import sys
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"\n{len(fns)} passed")
    sys.exit(0)
