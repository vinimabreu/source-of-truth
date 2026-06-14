"""The brief is built from the same KnowledgeBase the answers come from, so it
cannot disagree with the data it describes."""

import json
from datetime import date
from pathlib import Path

from app import report
from app.pipeline import centralize

DATA = str(Path(__file__).resolve().parent.parent / "data")
TRUTH = json.loads((Path(DATA) / "truth.json").read_text())
AS_OF = date(*(int(x) for x in TRUTH["as_of"].split("-")))
KB = centralize(DATA, AS_OF)
BRIEF = report.build(KB)


def test_brief_counts_reconcile_with_the_knowledge_base():
    assert BRIEF.source_count == len(KB.sources)
    assert BRIEF.chunk_count == len(KB.chunks)
    assert BRIEF.value_conflicts == len([c for c in KB.conflicts if c.kind == "value"])
    assert BRIEF.duplicate_count == len(KB.duplicates)
    assert BRIEF.stale_sources == [s.source_id for s in KB.stale]


def test_brief_matches_the_planted_truth():
    assert BRIEF.source_count == 4
    assert BRIEF.value_conflicts == 2
    assert BRIEF.duplicate_count == 1
    assert BRIEF.stale_sources == TRUTH["stale_sources"]


def test_markdown_brief_shows_the_conflicts_and_the_stale_source():
    text = report.render_markdown(BRIEF, KB)
    assert "# Knowledge brief" in text
    assert "Conflicts found" in text
    assert "refund window" in text and "team plan pricing" in text
    assert "policies" in text


def test_as_dict_is_machine_readable():
    d = BRIEF.as_dict()
    assert d["sources"] == 4
    assert d["conflicts"]["value"] == 2
    assert d["stale_sources"] == ["policies"]


if __name__ == "__main__":
    import sys
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"\n{len(fns)} passed")
    sys.exit(0)
