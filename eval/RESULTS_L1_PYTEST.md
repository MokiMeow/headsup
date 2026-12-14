# Layer 1 replication on pytest

Protocol: [PREREG_L1_PYTEST.md](PREREG_L1_PYTEST.md), committed before any pytest data was fetched (commit 92c4817).
Data: `data/l1_pytest/prs.jsonl` (sha256 in `data/l1_pytest/manifest.json`), snapshot `25a8658c90` of pytest-dev/pytest.
Raw results: `eval/results/layer1_pytest_sqlite.json` and `_per_query.json`. Rerun: `python scripts/fetch_l1_pytest.py --index`
then `python eval/run_layer1.py --dataset pytest`.

## What was run
- 250 merged pytest PRs (Oct 2025 to Dec 2026, 91 authors, bots excluded) that edit non-test source under `src/`.
- Each PR's title and body is the query; the other 249 are candidates. A candidate is positive when it edits a non-test
  source file the query PR also edits. 248 of 250 queries have at least one positive; the median query has 12.
- Every arm, tokenizer, fusion constant and graph rule is the Django Layer 1 code, unchanged. The only changes are the
  ones the protocol lists for the `src/` layout.

## Results (all 250 queries)

| Arm | Recall@5 | Precision@5 | MRR | nDCG@10 |
|---|---:|---:|---:|---:|
| popularity | 0.093 | 0.378 | 0.512 | 0.377 |
| bm25 | 0.187 | 0.443 | 0.736 | 0.472 |
| dense | 0.193 | 0.489 | 0.767 | 0.521 |
| hybrid (vector baseline) | 0.223 | 0.517 | 0.803 | 0.551 |
| grep | 0.172 | 0.422 | 0.659 | 0.439 |
| graph | 0.147 | 0.430 | 0.614 | 0.464 |
| graph_control (no walk) | 0.143 | 0.423 | 0.595 | 0.458 |
| **headsup** (hybrid + graph) | **0.232** | **0.572** | 0.760 | **0.606** |
| headsup_control (no walk) | 0.233 | 0.574 | 0.764 | 0.617 |
| oracle ceiling | 0.481 | 0.932 | 0.992 | 0.992 |

HeadsUp minus hybrid, paired bootstrap over queries (10,000 resamples, seed 42), in points. Django run 1 is the
preregistered result of record; Django run 2 is the same protocol after the logged case-sensitivity fix (eval/PREREG.md)
and is the exact code this pytest run used. Rerunning Django with today's code (`--tag repro`) matches run 2 on all
205 queries in every arm.

| Metric | Django run 1 (record) | Django run 2 (same code) | pytest (this run) |
|---|---|---|---|
| Precision@5 | +8.7 (95% CI +5.0 to +12.3) | +8.8 (+5.1 to +12.5) | **+5.5 (+2.7 to +8.5)** |
| nDCG@10 | +8.2 (+3.9 to +12.2) | +8.6 (+4.3 to +12.8) | **+5.5 (+2.8 to +8.3)** |
| Recall@5 (primary) | +2.7 (-0.8 to +6.1), n.s. | +1.9 (-1.8 to +5.4), n.s. | +0.9 (-1.1 to +2.9), n.s. |
| MRR | +3.2 (-2.9 to +9.1), n.s. | +3.3 (-2.8 to +9.3), n.s. | -4.3 (-8.9 to +0.4), n.s. |

## Reading it plainly
- The two significant Django gains replicate on a second codebase: HeadsUp's top 5 holds more PRs that really touch the
  same files, and its top 10 is ordered better. The effect is smaller on pytest (+5.5 against +8.7 and +8.2).
- The primary metric, recall@5, is again not significant. Positives are many (median 12), so five slots can hold only a
  fraction of them, and both systems fill most slots correctly.
- MRR is lower for HeadsUp on pytest (not significant): hybrid more often puts one positive first; HeadsUp puts more
  positives in the top 5 overall.
- The 2-hop walk adds nothing here either (headsup vs headsup_control: -0.05 points recall@5, CI -0.7 to +0.6). As on
  Django and CrossCodeEval, the gain comes from mapping task text onto declarations and files in the code graph, then
  scoring candidates by the declarations their diffs touch.
- The graph arm alone loses to bm25 (-4.0 recall@5, significant). The graph helps as a second signal fused with text
  retrieval, not as a replacement for it.
