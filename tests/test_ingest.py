"""Reading four formats into one shape, with provenance and a content hash."""

import json
from pathlib import Path

from app.ingest import _hash, changed_sources, ingest_all

DATA = str(Path(__file__).resolve().parent.parent / "data")
TRUTH = json.loads((Path(DATA) / "truth.json").read_text())
SOURCES, CHUNKS = ingest_all(DATA)


def test_every_manifest_source_is_read_with_its_kind():
    kinds = {s.id: s.kind for s in SOURCES}
    assert kinds == {"handbook": "markdown", "faq": "faq", "wiki": "html", "policies": "text"}


def test_each_source_gets_a_content_hash():
    for s in SOURCES:
        assert len(s.content_hash) == 16    # so an unchanged source can be skipped on re-sync


def test_chunks_carry_their_source_and_heading():
    handbook = [c for c in CHUNKS if c.source_id == "handbook"]
    assert [c.heading for c in handbook][:2] == ["Refund window", "Team plan pricing"]
    assert handbook[0].ref == "handbook#0"


def test_html_and_faq_bodies_are_extracted_not_just_markdown():
    wiki_pricing = next(c for c in CHUNKS if c.source_id == "wiki" and "pricing" in c.heading.lower())
    assert "$8" in wiki_pricing.text                 # parsed out of <p> in the HTML
    faq = next(c for c in CHUNKS if c.source_id == "faq")
    assert faq.heading.endswith("?")                 # the FAQ question became the heading


def test_total_chunk_count_is_stable():
    # 5 handbook + 4 faq + 3 wiki + 2 policies
    assert len(CHUNKS) == 14


def test_content_hash_is_stable_and_changes_with_bytes():
    assert _hash(b"same bytes") == _hash(b"same bytes")
    assert _hash(b"same bytes") != _hash(b"other bytes")


def test_changed_sources_detects_only_what_changed():
    known = {s.id: s.content_hash for s in SOURCES}
    assert changed_sources(DATA, known) == []                 # nothing changed
    known["handbook"] = "0000000000000000"                    # pretend the cache is stale
    assert changed_sources(DATA, known) == ["handbook"]
    assert changed_sources(DATA, {}) == [s.id for s in SOURCES]  # no cache => all changed


if __name__ == "__main__":
    import sys
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"\n{len(fns)} passed")
    sys.exit(0)
