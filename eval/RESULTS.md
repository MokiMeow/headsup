# Layer 1 results (SQLite store, first and only scored run)

Protocol: `eval/PREREG.md` (committed in e052a23 before this run). 205 queries, 204 candidates each.
Raw: `eval/results/layer1_sqlite.json`, per query: `eval/results/layer1_sqlite_per_query.json`.

| Arm | R@5 (primary) | P@5 | MRR | nDCG@10 | STALE-pairs R@5 | p50 ms |
|---|---|---|---|---|---|---|
| popularity | 0.073 | 0.275 | 0.409 | 0.267 | 0.026 | 0 |
| bm25 | 0.249 | 0.362 | 0.639 | 0.440 | 0.227 | 18 |
| dense (bge-small) | 0.251 | 0.353 | 0.648 | 0.452 | 0.218 | 0.1 |
| hybrid (RRF) | 0.289 | 0.394 | 0.686 | 0.495 | 0.253 | 0 |
| grep identifiers | 0.125 | 0.272 | 0.497 | 0.292 | 0.088 | 2 |
| graph | 0.255 | 0.369 | 0.514 | 0.448 | 0.219 | 180 |
| graph_control (no walk) | 0.262 | 0.371 | 0.512 | 0.454 | 0.230 | 156 |
| **headsup** (hybrid + graph) | **0.316** | **0.481** | **0.718** | **0.577** | **0.286** | 0 |
| headsup_control | 0.323 | 0.485 | 0.714 | 0.575 | 0.300 | 0 |
| oracle ceiling | 0.591 | 0.847 | 1.000 | 1.000 | 0.548 | |

Paired bootstrap, 10,000 resamples, seed 42 (difference, 95% CI, wins/ties/losses over 205 queries):

| Comparison | Metric | Diff | 95% CI | W/T/L |
|---|---|---|---|---|
| headsup vs hybrid | R@5 (primary) | +0.027 | -0.008 to +0.061 | 92/77/36 |
| headsup vs hybrid | P@5 | +0.087 | +0.050 to +0.123 | 92/77/36 |
| headsup vs hybrid | nDCG@10 | +0.082 | +0.039 to +0.122 | 131/15/59 |
| headsup vs hybrid | MRR | +0.032 | -0.029 to +0.091 | 71/89/45 |
| headsup vs hybrid | STALE-pairs R@5 | +0.033 | -0.016 to +0.081 | 48/137/20 |
| headsup vs headsup_control | R@5 | -0.007 | -0.018 to +0.004 | 11/177/17 |
| graph vs graph_control | R@5 | -0.007 | -0.020 to +0.002 | 3/196/6 |

## What this says, plainly
1. The primary result is not significant: adding the SelfGraph code graph to hybrid vector retrieval raised
   recall@5 by 2.7 points, but the CI crosses zero.
2. Precision@5 (+8.7 points) and nDCG@10 (+8.2) improved with CIs above zero. In alert terms: of the 5
   PRs HeadsUp shows, 2.4 on average are real overlaps, against 2.0 for hybrid vector retrieval.
3. The gain comes from grounding task text in the code index (text to functions, classes and files), not
   from the 2-hop walk. With the walk turned off the numbers are the same or slightly better. This is
   expected for a file-overlap label: a walk reaches callers in other files, which this label scores as
   wrong even when they are real dependencies. Measuring the walk needs an impact or breakage label
   (Layer 2).
4. Seeds: every query got at least one seed. 1,992 of 2,128 seed hits came from SelfGraph lexical search,
   136 from identifiers in the text. 587 identifiers in queries resolved to nothing in the 2023 snapshot.
5. 109 of 398 candidate file changes mapped to no named declaration (file-level only).

## Run 2: after the case-matching fix (see PREREG change log)
Raw: `eval/results/layer1_sqlite_v2fix.json`. Name matching was case-sensitive against lowercase
SelfGraph ids, so CamelCase names never matched. Fixing it moved the numbers a little and changed no
conclusion:

| Comparison | Metric | Run 1 (of record) | Run 2 (fixed) |
|---|---|---|---|
| headsup vs hybrid | R@5 | +0.027 (-0.008 to +0.061) | +0.019 (-0.018 to +0.054) |
| headsup | P@5 / nDCG@10 | 0.481 / 0.577 | 0.482 / 0.581 |
| graph vs graph_control | R@5 | -0.007 (-0.020 to +0.002) | -0.012 (-0.025 to -0.001) |

Identifier-resolved seeds rose from 136 to 386 and unresolved identifiers fell from 587 to 412. The
walk still adds nothing on file-overlap labels; in run 2 it costs a little recall, with a CI just below zero.

Store parity on HydraDB: see below once run.

# Layer 2 pilot results
Protocol: `eval/PREREG_LAYER2.md` (with its change log). 12 STALE-bench tasks x 3 conditions, one Codex
run each (gpt-6.1-sol, low effort). Raw diffs and grades: `eval/layer2/runs.jsonl`.

| Condition | Runs | Passed after merge | Silent break | Merge conflict | Median agent time |
|---|---|---|---|---|---|
| No briefing | 12 | 0 | 12 | 0 | 63 s |
| Vector briefing (hybrid BM25 + dense) | 12 | 10 | 1 | 1 | 254 s |
| HeadsUp briefing (code graph) | 12 | 9 | 1 | 2 | 200 s |

- Without a briefing every run broke after the merge, all with `NameError` on the renamed helper. This
  reproduces STALE-bench's 97% blind interference with a different agent.
- With either briefing, 9 or 10 of 12 passed. Each briefed silent break (vector: strip_tags, HeadsUp:
  phone2numeric) is the one case where that briefing missed the right change.
- The 3 merge conflicts are agents that wrote code working with both names, placed next to the renamed
  line. Git stops the merge, so nothing breaks silently. We still count them as failures.
- HeadsUp and vector are tied on this tier. STALE's task text names the helper, so plain text search
  finds the rename too. This pilot shows the value of a pre-flight briefing; it does not show the graph
  beating vector retrieval.
- Briefed agents spent 3 to 4 times longer, mostly reading the other change before writing.
- 2 earlier runs under the first prompt ("use only the code in this checkout") both broke; kept in
  `eval/layer2/runs_v0.jsonl`.
