# Preregistration: Layer 1 on three more repositories (Sentry, pydantic, black)

Frozen and committed before any data from these repositories is fetched or scored.
Any change after the first scored run is logged at the bottom with a reason, and both versions are reported.

## Why
Layer 1 found HeadsUp ranks file-overlapping PRs better than hybrid vector search on Django (precision@5 and nDCG@10,
significant) and the pytest replication repeated it (eval/RESULTS_L1_PYTEST.md). This run adds three repositories
chosen before looking at any of their data:
- **getsentry/sentry**: a company's production monorepo, large and fast-moving, with many authors (the user's team
  contributes to it). The closest public stand-in for "many teams, one product".
- **pydantic/pydantic**: a medium library with the package at the repository root.
- **psf/black**: a small-to-medium codebase with a `src/` layout.

## What is fixed now
- Repositories, branches, source definitions, path rules and index exclusions: `eval/l1_repos.py`, as committed with
  this file. Migrations, test utilities and static assets are excluded from Sentry's source definition and index.
- PRs: the most recent 250 merged, non-bot PRs per repository that edit non-test source (Sentry: from the 600 most
  recently merged; others: from 1,200). Query = title + body; candidates = the other PRs; positive = shares a
  non-test source file. Code snapshot: the default branch at fetch time, recorded in each manifest.
- Arms, metrics, statistics: exactly eval/PREREG.md and the pytest replication (v1 HeadsUp = RRF of hybrid and graph;
  primary recall@5; precision@5, nDCG@10, MRR; paired bootstrap, 10,000 resamples, seed 42). No parameter is tuned.

## Held-out use
These three repositories are also the held-out set for any later HeadsUp ranking change ("v2"). A v2 may only be
designed on Django and pytest data, must be committed in full before it is run on these three, and is reported
next to v1 whatever the outcome. v1 stays the result of record.

## v2 candidates and the selection rule (committed before any candidate is scored anywhere)
Three candidate rankings, all reciprocal rank fusion (k=60) of existing arms, no new parameters:
- `v2_pop`: hybrid + graph + popularity (a query-independent prior: PRs that touch often-edited files collide more)
- `v2_flat`: bm25 + dense + graph (flat fusion instead of nesting bm25 and dense inside hybrid)
- `v2_flatpop`: bm25 + dense + graph + popularity
Selection: run all three on the dev repositories only (Django run 2 code, pytest). Pick the candidate with the highest
mean of (precision@5 + nDCG@10) averaged over the two dev repositories. Ties go to the simpler candidate (fewer inputs).
The chosen one is then scored on the held-out repositories (black, pydantic, Sentry) exactly once and reported next
to v1. black's v1 numbers were seen before this rule was written; its v2 numbers were not, and no v2 number exists for
any repository yet. v1 (`headsup`) stays the result of record.

## Licence handling
pytest, pydantic and black are MIT: their PR diffs are committed as data. Sentry is FSL-licensed: only PR numbers,
metadata hashes and the manifest are committed; `scripts/fetch_l1_repo.py --repo sentry` rebuilds the diffs.

## Change log
- v2 selection, from dev runs only (eval/results/layer1_sqlite_v2dev.json, layer1_pytest_sqlite_v2dev.json), rule score =
  mean over Django and pytest of (precision@5 + nDCG@10): hybrid 0.978, v1 headsup 1.121, v2_pop 0.958, v2_flat 1.154,
  v2_flatpop 1.075. **Selected: v2_flat.** The popularity prior lowered every metric on both dev repositories, so that
  idea is rejected. Committed before v2 is scored on black, pydantic or Sentry.
- Follow-up ablation, declared before it is run anywhere: `v2_flat_control` = RRF(bm25, dense, graph_control), the
  selected v2 with the call-graph walk turned off (code-graph seeds only). Compared with v2_flat on every repository
  (paired bootstrap, same settings). Question: does following graph edges add anything to v2? Reported whatever the
  outcome. Also fixed after review: the runner scores every v2 candidate on every repository; only v2_flat was
  selected, and only its held-out numbers are reported as results.
- Ablation result (eval/results/layer1_v2_walk_ablation.json): v2_flat minus v2_flat_control, recall@5 / nDCG@10 points:
  Django -1.5 / -0.4, pytest -0.6 / -0.8, black +0.1 / -0.8, pydantic -0.2 / -0.3. The walk adds nothing and slightly
  hurts in places. v2's gain over hybrid comes from the code graph's entities (task text mapped onto real functions,
  classes and files), not from following call edges. v2_flat stays the reported configuration; no new variant is
  selected from this.
- Sentry deviation: only 184 of the 600 most recently merged PRs met the source rule (non-bot, edits non-test Python
  under src/sentry/), so the Sentry set has 184 PRs, not 250. All 184 were used; nothing else changed.
- Sentry result (held-out, scored once): v2_flat minus hybrid, recall@5 +0.6 (-2.2 to +3.2), precision@5 +2.2
  (+0.0 to +4.3), nDCG@10 +2.6 (-0.1 to +5.2), MRR +2.4 (-1.7 to +6.3). Same direction, not clearly significant.
- Correction after review: the ablation summary first omitted Sentry, whose held-out file already held
  v2_flat_control. Sentry walk on minus walk off: recall@5 +2.4 (+0.8 to +4.3), precision@5 +2.7 (+0.7 to +5.1),
  nDCG@10 +1.9 (+0.3 to +3.7), MRR +2.0 (-0.5 to +4.7). The walk helps on Sentry and not on the four libraries.
