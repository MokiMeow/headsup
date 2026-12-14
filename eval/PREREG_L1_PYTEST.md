# Preregistration: Layer 1 replication on a second repository (pytest)

Frozen and committed before any pytest data is fetched or any arm is scored.
Any change after the first scored run is logged at the bottom with a reason, and both versions are reported.

## Why
Layer 1 (eval/PREREG.md) found that HeadsUp ranks file-overlapping PRs better than hybrid vector search on Django:
precision@5 +8.7 points and nDCG@10 +8.2, both significant; recall@5 +2.7, not significant. One repository is one
data point. This run asks whether that result holds, unchanged, on a different real codebase with different
authors, layout and coding style. It is a replication, not a new design: nothing is tuned on pytest.

## Repository and snapshot
- Repository: github.com/pytest-dev/pytest (MIT). Default branch `main`.
- Code snapshot: the `main` commit at fetch time, recorded in `data/l1_pytest/manifest.json`. All PRs are
  older than the snapshot, so, as on Django, the index can hold code that some PRs added. Disclosed, same as Layer 1.

## PRs (queries and candidates)
- The most recent 250 merged pull requests (by merge time, before the snapshot) whose changed files include at
  least one non-test source file matching `src/_pytest/**/*.py` or `src/pytest/**/*.py`.
- For each: title, body and the PR diff restricted to those source files (`gh pr view`, `gh pr diff`, read-only).
- Queries: all selected PRs. Candidates for a query: all the others.
- Bot PRs (author login ending in `[bot]`) are excluded before selection, as dependency bumps have no task text.

## Labels
- Primary: two PRs are positive when they share at least one non-test source file as defined above.
- There is no secondary label (no STALE validation exists for pytest).

## Arms, metrics, statistics
Identical to eval/PREREG.md: popularity, bm25, dense (fastembed BAAI/bge-small-en-v1.5), hybrid (RRF k=60),
grep, graph, graph_control, headsup (RRF of hybrid and graph), headsup_control, oracle. Same tokenizer, chunking,
fusion constant, graph walk (2 hops over CALLS, CONSTRUCTS, EXTENDS), scoring and seed rules.
Primary metric recall@5; secondary precision@5, nDCG@10, MRR; paired bootstrap 95% CI (10,000 resamples, seed 42)
for headsup vs hybrid. Same code path: eval/run_layer1.py with a `--dataset pytest` switch.

## The only changes, all forced by the repository layout (none tunes a score)
1. Template cleaning: pytest's PR template has different boilerplate. Cleaning removes HTML comments, checkbox
   lines and URLs as before, plus pytest's template lines (the "Thanks for submitting a PR" checklist text).
2. Path rules: Django's package sits at the repository root (`django/...`); pytest uses a `src/` layout. The graph
   arm's file-path and dotted-module resolution accept the indexed file paths as they are (`src/_pytest/...`) and
   map a dotted module `_pytest.x.y` to `src/_pytest/x/y.py`. On Django the rules are unchanged (checked: the
   Django Layer 1 numbers must reproduce exactly after the change, or the change is reverted).
3. Diff parsing: pytest diffs come from `gh pr diff` (one unified diff per PR) instead of STALE's `code.patch`;
   both are standard `git diff` output and go through the same parser.

## Reporting
All arms, all metrics, with CIs, whatever the outcome, in eval/RESULTS_L1_PYTEST.md and the README. If HeadsUp does
not beat hybrid on pytest, the README says so next to the Django result.

## Change log
(empty)
