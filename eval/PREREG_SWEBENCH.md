# Layer 3 protocol: issue to code on SWE-bench Lite (frozen before the first scored run)

## Question
Given only an issue's text, which source file will its fix edit? This is the first step of a pre-flight
briefing (map the ticket onto the code). Does the SelfGraph code graph rank the right file higher than
vector retrieval over the same files?

## Data
SWE-bench Lite, official `test` split (`princeton-nlp/SWE-bench_Lite`), all 114 `django/django`
instances. Gold: the file each instance's gold `patch` edits (exactly one file for all 114).
Input text: `problem_statement` only (no hints, no tests, no patch).

## Corpus per instance
Every `.py` file under `django/` at the instance's `base_commit`, excluding `tests/`, `docs/`, `scripts/`,
`js_tests/`, `extras/` and `setup.py` (the same filter as the code index). The graph is the SelfGraph code
index of that same checkout: instances run in `created_at` order, and before each one the index is
updated to its base commit (`code.index`, which rewrites only changed files and retires the rest).
Nothing from after the base commit is visible to any arm.

## Arms (no LLM in any arm)
- `bm25`: BM25 over whole files (file path + content), SWE-bench's own retrieval baseline.
- `dense`: BAAI/bge-small-en-v1.5 over 300-word chunks with the file path prefixed; file score = best chunk.
- `hybrid`: RRF (k=60) of bm25 and dense. **The vector-RAG baseline.**
- `graph`: `CodeGraph.seeds(text, prose_names=True)` (identifiers, plain-word names, SelfGraph entity
  search), then the 2-hop walk over CALLS, CONSTRUCTS, EXTENDS; file score = sum over reached
  declarations in the file of 1/(1+distance), plus 0.5 if the file holds a seed. Same rule as Layer 1.
- `graph_control`: same, no walk (seeds and same-file declarations only).
- `headsup`: RRF (k=60) of hybrid and graph. **Ours.**
- `headsup_control`: RRF of hybrid and graph_control.

Files an arm does not score are ranked after the ones it does, by path, so every arm ranks every file.

## Metrics
Primary: Acc@5 (gold file in the top 5), `headsup` vs `hybrid`, paired bootstrap, 10,000 resamples,
seed 42. Secondary: Acc@1, Acc@3, Acc@10, MRR, query latency (index update time reported separately),
and the walk ablation (`headsup` vs `headsup_control`, `graph` vs `graph_control`).

## Reporting
All 114 instances, per-instance ranks, every arm. Failures (unresolved identifiers, empty seeds, gold
file missing from the corpus) are counted and reported, never dropped.
