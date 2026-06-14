"""The retriever ranks the right source on top, and a repeated query word does
not inflate the score. The abstention decision itself lives in the pipeline now
(it normalizes by query length), so it is tested there, against ask()."""

import json
from pathlib import Path

from app.config import DEFAULT
from app.ingest import ingest_all
from app.retrieve import BM25

DATA = str(Path(__file__).resolve().parent.parent / "data")
TRUTH = json.loads((Path(DATA) / "truth.json").read_text())
_, CHUNKS = ingest_all(DATA)
BM = BM25(CHUNKS)


def test_top_hit_comes_from_an_expected_source():
    for case in TRUTH["answerable"]:
        hits = BM.search(case["q"], DEFAULT.top_k)
        assert hits, case["q"]
        assert hits[0][0].source_id in case["sources"], case["q"]


def test_a_repeated_query_word_does_not_inflate_the_score():
    once = BM.search("refund", DEFAULT.top_k)[0][1]
    thrice = BM.search("refund refund refund", DEFAULT.top_k)[0][1]
    assert once == thrice            # distinct terms only, not per-occurrence


def test_an_off_topic_query_scores_below_a_real_one():
    real = BM.search("refund window", DEFAULT.top_k)[0][1]
    junk = BM.search("Is there an Android app?", DEFAULT.top_k)
    assert (junk[0][1] if junk else 0.0) < real


if __name__ == "__main__":
    import sys
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"\n{len(fns)} passed")
    sys.exit(0)
