# source-of-truth

Your knowledge is scattered across a handbook, an FAQ, an exported wiki, a
policies file. This pulls them into one place you can ask, and does the thing a
single-source chatbot never can: it tells you **where two of your sources
disagree**, which ones are **stale**, and it refuses when the answer is not there.

![architecture](docs/architecture.png)

Most "AI over our docs" tools quietly assume the docs agree with each other.
Real company knowledge does not. The handbook says refunds are 30 days, the FAQ
says 14, and a naive RAG will confidently answer whichever passage scored higher
and never tell you the other one exists. This finds the contradiction and shows
you both sides, so you fix the source instead of shipping the wrong answer.

## Run it (no API key)

```
python main.py centralize
```

It reads the four bundled sources and prints what pulling them together
surfaces. A real captured run:

```
# Knowledge brief

**Sources centralized:** 4
**Passages indexed:** 14

## Conflicts found
- faq, handbook disagree on 'refund window' (duration: 14, 30)
- handbook, wiki disagree on 'team plan pricing' (money: 10, 8)

## Duplicates merged
- 1 passage(s) stated by more than one source

## Stale sources
- policies (version 2023-01-10, 1251 days old)
```

Then ask it something, still no key:

```
$ python main.py ask "What is the refund window?"

Your sources disagree on this, so I won't pick one for you. faq, handbook
disagree on 'refund window' (duration: 14, 30). Decide which source is current
before relying on it.

[!] contested topic, the sources disagree

sources:
  [faq#0] What is the refund window? (score 6.77)
  [handbook#0] Refund window (score 4.12)
```

```
$ python main.py ask "How long are deleted files kept?"

Deleted files are kept for 7 days before they are permanently removed from our servers.

[!] a cited source is stale

sources:
  [policies#0] Data retention (score 6.47) stale
```

```
$ python main.py ask "What is your stock price?"

I don't know. The sources don't cover that.
```

## What it does that a single-corpus chatbot can't

- **Ingests many formats from many places.** Markdown, a JSON FAQ, an HTML wiki
  export, a plaintext policies file, all into one shape with provenance. Adding
  a source is a line in the manifest, not a code change.
- **Detects conflicts between sources.** When two sources cover the same thing
  and state a different value, it flags it instead of silently answering one.
- **Flags stale sources.** Every source carries a version date. An answer drawn
  from a source past the freshness window is marked, so you know to double-check.
- **Refuses honestly.** Ask something the sources do not cover and it says so,
  rather than stretching a loosely related passage into an answer.

## How it decides two sources conflict

For every pair of passages from different sources, it measures how much they are
about the same thing (token overlap), then compares the salient values inside
them: money, durations, percentages. Same topic with no value in common is a
conflict. Same topic, nearly the same words, no disagreement is a duplicate to
merge. Two sources that share a value are agreeing, and need no flag. A topic
contested by three or more sources is clustered into one conflict, not a pile of
pairwise ones.

The thresholds are measured against the bundled corpus, not guessed. Real
same-topic pairs score from 0.41 up to 1.0 (a verbatim duplicate), while the
nearest unrelated pair scores below 0.20, so the same-topic line sits at 0.35
with margin on both sides. The abstention floor runs on a length-normalized
score (the top BM25 score divided by the square root of the query length, so a
real one-word query like "retention" is not abstained on just for being short):
real queries normalize to 2.16 and up, an off-topic "stock price" to 1.35, so
the floor is 1.9.

One honest caveat: this similarity is lexical, so these thresholds assume your
sources share surface vocabulary. A conflict written in entirely different words
is the model layer's job, not the rule's, the same as the semantic conflict
below. Re-measure the numbers on your own corpus.

## The measured finding: where the rule ends and a model earns its keep

The conflict rule is honest about its own limit. It only sees a conflict that
turns on a value it can extract and compare. Run against the corpus, it catches
**two of the three planted conflicts**: the refund window (30 days vs 14) and
the Team plan price ($10 vs $8).

The one it misses is the third: the handbook says the product is "available in
every region worldwide", the FAQ says it is "not offered in the EU". Those
contradict each other in meaning, but they share no number for the rule to
compare, so the rule cannot see it.

That single gap is the entire case for the model layer. `ClaudeSemanticFinder`
reads the same-topic passages and proposes which ones contradict each other in
meaning, and the pipeline treats its output like any other conflict:

```
the model proposes which passages disagree; the pipeline disposes of them the same way.
```

The offline test `test_the_pipeline_ingests_a_semantic_finders_output_as_a_conflict`
pins the integration contract (a finder's output becomes a first-class conflict)
with a scripted stand-in and no key. It does not, and does not claim to, prove
detection by itself: that is the model's job, behind the same interface. The
default run is fully offline and deterministic; the model is an upgrade for the
conflicts that turn on meaning, and for fluent answers (`ask --claude`), never a
dependency.

## What it delivers

```
the knowledge brief   conflicts, duplicates merged, stale sources, counted
an answer             grounded in the retrieved passages, with citations
the flags on it       contested (sources disagree) and stale (old source)
an honest refusal     when the question is outside the sources
```

## How it is built

```
app/ingest.py    read markdown / faq / html / text into chunks with provenance
app/retrieve.py  a pure-Python BM25 retriever, no embeddings, no key
app/facts.py     pull the comparable values (money, duration, percent) from a passage
app/conflict.py  cross-source conflict + duplicate detection, and staleness
app/llm.py       the answerer (heuristic / scripted / Claude) and the semantic finder
app/pipeline.py  centralize() builds the base, ask() answers one question from it
app/report.py    the brief, built from the same base so it cannot drift
data/generate.py the four-format corpus and its ground truth, by construction
```

The default path uses no embeddings server, no vector database, and no API key.
BM25 is the right retriever for help-desk content, where the words people type
are the words in the docs. For corpora full of paraphrase the retriever is one
swap behind the `Retriever` interface.

## Tests

```
python -m pytest          # or: python tests/<file>.py
```

29 tests, all offline, no API key. They are scored against truth by
construction: every conflict, duplicate and stale source in the bundled corpus
was planted on purpose and recorded in `data/truth.json`, so the suite measures
recall against a known answer rather than checking that the code merely runs.
The conflict tests require both value conflicts to be found, the semantic one to
be correctly missed by the rule, two sources that agree on a value to NOT be
flagged, and three sources on one topic to cluster into a single conflict; the
pipeline tests pin that a contested answer shows both values, a stale source is
flagged on its answer, a terse one-word query is answered rather than abstained
on, and an out-of-corpus question is refused with no citations; the report test
proves the brief cannot disagree with the base it is built from.

## Scope and notes

This is the centralize-and-answer layer. It does not crawl your tools for you
(point it at exported files, or add a reader per source), and the default path
does no network calls, so every answer is reproducible from the question in
front of it. Conflict detection is deliberately value-level in the rule, with
the model as the second layer for meaning. Give each source an honest version
date in the manifest and the staleness flags do the rest.
