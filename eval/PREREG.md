# Preregistration: HeadsUp Layer 1 (file-overlap retrieval)

Frozen before any arm is scored. Agreed in a review with GPT-6.1 Sol (high), 2026-12-14.
Any change after the first scored run is logged at the bottom with a reason, and both versions are reported.

## Claim we are testing
Given only the text of a task (a PR's title and body), can a system rank the other PRs that will edit
the same non-test Django Python files? We call this "predicting file overlap". File overlap is a warning
proxy: it does not mean the two changes conflict or break each other.

This is a custom retrieval evaluation built from public STALE-bench artifacts. It is not STALE's official
task. The PR pool is retrospective: we have no open/merge timestamps, so we do not call candidates "in flight".

## Data
- Source: `vendor/STALE-bench` (github.com/illinoisdata/STALE-bench), commit pinned in `eval/manifest.json`.
- PRs: the 205 Django PRs that appear in `instances/django.jsonl`. For each PR: `patches/django/pr<N>/meta.json`
  (title, body, code_files) and `code.patch`.
- Queries: all 205 PRs. Candidates for a query: the other 204.

## Labels
- Primary: two PRs are positive when their gold `code_files` share at least one file matching `django/**/*.py`
  outside any `tests/` folder.
- Secondary: STALE's 417 validated coupled pairs. Reported separately and called "STALE-validated pairs",
  never "confirmed collisions".

## What each arm may see
- Query side: the query PR's title + body only, after the same template cleaning for every arm.
  The query PR's own patch, files and labels are never used.
- Candidate side: each candidate's title + body + `code.patch` text, identical for every arm.
- The graph arms also see a code index of Django source at a frozen snapshot commit (the octopus merge base
  of all 152 STALE base commits, so no future source). This extra information is the system's advantage
  and is disclosed.

## Template cleaning (all arms, query and candidate)
Remove HTML comments, the Django PR template headings ("Trac ticket number", "Branch description",
"AI Assistance Disclosure", "Checklist"), checkbox lines and URLs. Keep everything else, including file
paths and identifiers.

## Arms
1. `popularity`: query-independent. Candidates ranked by how many other PRs share a file with them (hub effect).
2. `bm25`: BM25 (rank_bm25, Okapi defaults) over candidate text; code tokens split on `_`, `.`, `/` and camelCase.
3. `dense`: fastembed `BAAI/bge-small-en-v1.5`, candidate text chunked to about 300 words, max cosine per PR.
4. `hybrid`: reciprocal rank fusion (k=60) of `bm25` and `dense`.
5. `grep`: identifiers and paths extracted from the query (backticked names, dotted names, snake_case,
   CamelCase, `*.py` paths), counted as exact matches in candidate diff text.
6. `graph`: query identifiers and title terms mapped to code entities in the snapshot index (exact name or
   alias match first, then SelfGraph `search` over Function/Method/Class/File, top 10). Expansion: up to 2 hops
   over CALLS, CONSTRUCTS and EXTENDS in both directions, plus declarations in the same file at 1 hop.
   Candidate score = sum over the entities the candidate's patch touches (mapped by file + hunk function
   names) of 1 / (1 + distance), plus 0.5 per touched file that holds a seed.
7. `graph_control`: identical to `graph` with traversal turned off (distance 0 seeds and same-file only).
8. `headsup`: RRF (k=60) of `hybrid` and `graph`. This is the product configuration.
9. `headsup_control`: RRF (k=60) of `hybrid` and `graph_control`.

## Metrics
- Primary: recall@5 (positives in the top 5 / all positives), averaged over the 205 queries.
- Secondary: MRR, precision@5, nDCG@10, the oracle recall@5 ceiling (min(5, positives) / positives),
  briefing size in tokens, p50/p95 latency per query.
- Strata: query has a body vs title only; query mentions a file path or code identifier vs not.
- Statistics: paired bootstrap 95% CI over queries (10,000 resamples, seed 42) for `headsup` vs `hybrid`,
  `graph` vs `graph_control`, and `headsup` vs `headsup_control`. Per-query win/tie/loss counts.

## Primary comparison
`headsup` vs `hybrid` on recall@5 (does adding the graph to a strong vector baseline help?).
Supporting comparison: `headsup` vs `headsup_control` (is it the graph walk, not just the seeds?).

## Failure handling
Seeds that resolve to nothing and candidate hunks that map to no snapshot entity are counted and reported.
No query or candidate is excluded. A query with no seeds scores the graph arm as all-zero, which falls back
to the hybrid order inside `headsup` through RRF.

## Change log
- 2026-12-14, after run 1 (commit 6137a34). Bug found while building the CLI, not from looking at scores:
  SelfGraph stores entity ids in lowercase, and the name index matched case-sensitively, so CamelCase
  identifiers in queries (for example `InlineModelAdmin`) and CamelCase names in candidate patches never
  matched any entity. Fix: case-insensitive name matching in `headsup/codegraph.py`. No other change
  to arms, weights, labels or metrics. Run 1 (bugged) and run 2 (fixed) are both reported; run 1 stays
  the preregistered result of record.
