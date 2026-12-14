# Cost and latency from saved runs

Each cell shows **median / p90**. The p90 is the observation at rank ceil(0.90 x n), counting from one. A smaller n in a cell counts only questions with that measurement. Recorded zeros can reflect rounding.

Question counts describe this snapshot, including partial runs. Input tokens include cached tokens. Retry totals include both attempts when recorded. Seconds per question use the saved run timer. Retrieval is shown separately. The logs contain no dollar charges.

## Layer 1

The summaries give retrieval p50 in milliseconds, converted here to seconds. The per-query files contain scores only. A p95 cannot supply a p90. Hybrid, HeadsUp, its control and the oracle use untimed placeholders.

### black_sqlite

Source `eval/results/layer1_black_sqlite.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 250 | not recorded | not recorded | not recorded | 0 / not recorded |
| bm25 | 250 | not recorded | not recorded | not recorded | 0.0301 / not recorded |
| dense | 250 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| hybrid | 250 | not recorded | not recorded | not recorded | not recorded |
| grep | 250 | not recorded | not recorded | not recorded | 0.0067 / not recorded |
| graph | 250 | not recorded | not recorded | not recorded | 0.0104 / not recorded |
| graph_control | 250 | not recorded | not recorded | not recorded | 0.0066 / not recorded |
| headsup | 250 | not recorded | not recorded | not recorded | not recorded |
| headsup_control | 250 | not recorded | not recorded | not recorded | not recorded |
| oracle | 250 | not recorded | not recorded | not recorded | not recorded |

### black_sqlite_abl

Source `eval/results/layer1_black_sqlite_abl.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 250 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| bm25 | 250 | not recorded | not recorded | not recorded | 0.0847 / not recorded |
| dense | 250 | not recorded | not recorded | not recorded | 0.0003 / not recorded |
| hybrid | 250 | not recorded | not recorded | not recorded | not recorded |
| grep | 250 | not recorded | not recorded | not recorded | 0.0134 / not recorded |
| graph | 250 | not recorded | not recorded | not recorded | 0.0307 / not recorded |
| graph_control | 250 | not recorded | not recorded | not recorded | 0.0174 / not recorded |
| headsup | 250 | not recorded | not recorded | not recorded | not recorded |
| v2_pop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flatpop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat_control | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| headsup_control | 250 | not recorded | not recorded | not recorded | not recorded |
| oracle | 250 | not recorded | not recorded | not recorded | not recorded |

### black_sqlite_heldout

Source `eval/results/layer1_black_sqlite_heldout.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 250 | not recorded | not recorded | not recorded | 0 / not recorded |
| bm25 | 250 | not recorded | not recorded | not recorded | 0.032 / not recorded |
| dense | 250 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| hybrid | 250 | not recorded | not recorded | not recorded | not recorded |
| grep | 250 | not recorded | not recorded | not recorded | 0.007 / not recorded |
| graph | 250 | not recorded | not recorded | not recorded | 0.0112 / not recorded |
| graph_control | 250 | not recorded | not recorded | not recorded | 0.0069 / not recorded |
| headsup | 250 | not recorded | not recorded | not recorded | not recorded |
| v2_pop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flatpop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| headsup_control | 250 | not recorded | not recorded | not recorded | not recorded |
| oracle | 250 | not recorded | not recorded | not recorded | not recorded |

### hydradb_v2fix

Source `eval/results/layer1_hydradb_v2fix.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 205 | not recorded | not recorded | not recorded | 0 / not recorded |
| bm25 | 205 | not recorded | not recorded | not recorded | 0.0196 / not recorded |
| dense | 205 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| hybrid | 205 | not recorded | not recorded | not recorded | not recorded |
| grep | 205 | not recorded | not recorded | not recorded | 0.0025 / not recorded |
| graph | 205 | not recorded | not recorded | not recorded | 0.4743 / not recorded |
| graph_control | 205 | not recorded | not recorded | not recorded | 0.1574 / not recorded |
| headsup | 205 | not recorded | not recorded | not recorded | not recorded |
| headsup_control | 205 | not recorded | not recorded | not recorded | not recorded |
| oracle | 205 | not recorded | not recorded | not recorded | not recorded |

### pydantic_sqlite_abl

Source `eval/results/layer1_pydantic_sqlite_abl.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 250 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| bm25 | 250 | not recorded | not recorded | not recorded | 0.089 / not recorded |
| dense | 250 | not recorded | not recorded | not recorded | 0.0004 / not recorded |
| hybrid | 250 | not recorded | not recorded | not recorded | not recorded |
| grep | 250 | not recorded | not recorded | not recorded | 0.0242 / not recorded |
| graph | 250 | not recorded | not recorded | not recorded | 0.0958 / not recorded |
| graph_control | 250 | not recorded | not recorded | not recorded | 0.0523 / not recorded |
| headsup | 250 | not recorded | not recorded | not recorded | not recorded |
| v2_pop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flatpop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat_control | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| headsup_control | 250 | not recorded | not recorded | not recorded | not recorded |
| oracle | 250 | not recorded | not recorded | not recorded | not recorded |

### pydantic_sqlite_heldout

Source `eval/results/layer1_pydantic_sqlite_heldout.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 250 | not recorded | not recorded | not recorded | 0 / not recorded |
| bm25 | 250 | not recorded | not recorded | not recorded | 0.035 / not recorded |
| dense | 250 | not recorded | not recorded | not recorded | 0.0002 / not recorded |
| hybrid | 250 | not recorded | not recorded | not recorded | not recorded |
| grep | 250 | not recorded | not recorded | not recorded | 0.0096 / not recorded |
| graph | 250 | not recorded | not recorded | not recorded | 0.0511 / not recorded |
| graph_control | 250 | not recorded | not recorded | not recorded | 0.0274 / not recorded |
| headsup | 250 | not recorded | not recorded | not recorded | not recorded |
| v2_pop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flatpop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| headsup_control | 250 | not recorded | not recorded | not recorded | not recorded |
| oracle | 250 | not recorded | not recorded | not recorded | not recorded |

### pytest_sqlite

Source `eval/results/layer1_pytest_sqlite.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 250 | not recorded | not recorded | not recorded | 0 / not recorded |
| bm25 | 250 | not recorded | not recorded | not recorded | 0.0289 / not recorded |
| dense | 250 | not recorded | not recorded | not recorded | 0.0002 / not recorded |
| hybrid | 250 | not recorded | not recorded | not recorded | not recorded |
| grep | 250 | not recorded | not recorded | not recorded | 0.0056 / not recorded |
| graph | 250 | not recorded | not recorded | not recorded | 0.0478 / not recorded |
| graph_control | 250 | not recorded | not recorded | not recorded | 0.0359 / not recorded |
| headsup | 250 | not recorded | not recorded | not recorded | not recorded |
| headsup_control | 250 | not recorded | not recorded | not recorded | not recorded |
| oracle | 250 | not recorded | not recorded | not recorded | not recorded |

### pytest_sqlite_abl

Source `eval/results/layer1_pytest_sqlite_abl.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 250 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| bm25 | 250 | not recorded | not recorded | not recorded | 0.0693 / not recorded |
| dense | 250 | not recorded | not recorded | not recorded | 0.0003 / not recorded |
| hybrid | 250 | not recorded | not recorded | not recorded | not recorded |
| grep | 250 | not recorded | not recorded | not recorded | 0.0114 / not recorded |
| graph | 250 | not recorded | not recorded | not recorded | 0.0764 / not recorded |
| graph_control | 250 | not recorded | not recorded | not recorded | 0.0349 / not recorded |
| headsup | 250 | not recorded | not recorded | not recorded | not recorded |
| v2_pop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flatpop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat_control | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| headsup_control | 250 | not recorded | not recorded | not recorded | not recorded |
| oracle | 250 | not recorded | not recorded | not recorded | not recorded |

### pytest_sqlite_v2dev

Source `eval/results/layer1_pytest_sqlite_v2dev.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 250 | not recorded | not recorded | not recorded | 0 / not recorded |
| bm25 | 250 | not recorded | not recorded | not recorded | 0.0291 / not recorded |
| dense | 250 | not recorded | not recorded | not recorded | 0.0002 / not recorded |
| hybrid | 250 | not recorded | not recorded | not recorded | not recorded |
| grep | 250 | not recorded | not recorded | not recorded | 0.0055 / not recorded |
| graph | 250 | not recorded | not recorded | not recorded | 0.0284 / not recorded |
| graph_control | 250 | not recorded | not recorded | not recorded | 0.0138 / not recorded |
| headsup | 250 | not recorded | not recorded | not recorded | not recorded |
| v2_pop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flatpop | 250 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| headsup_control | 250 | not recorded | not recorded | not recorded | not recorded |
| oracle | 250 | not recorded | not recorded | not recorded | not recorded |

### sentry_sqlite_heldout

Source `eval/results/layer1_sentry_sqlite_heldout.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 184 | not recorded | not recorded | not recorded | 0 / not recorded |
| bm25 | 184 | not recorded | not recorded | not recorded | 0.0326 / not recorded |
| dense | 184 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| hybrid | 184 | not recorded | not recorded | not recorded | not recorded |
| grep | 184 | not recorded | not recorded | not recorded | 0.0028 / not recorded |
| graph | 184 | not recorded | not recorded | not recorded | 0.292 / not recorded |
| graph_control | 184 | not recorded | not recorded | not recorded | 0.1975 / not recorded |
| headsup | 184 | not recorded | not recorded | not recorded | not recorded |
| v2_pop | 184 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat | 184 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flatpop | 184 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat_control | 184 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| headsup_control | 184 | not recorded | not recorded | not recorded | not recorded |
| oracle | 184 | not recorded | not recorded | not recorded | not recorded |

### sqlite

Source `eval/results/layer1_sqlite.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 205 | not recorded | not recorded | not recorded | 0 / not recorded |
| bm25 | 205 | not recorded | not recorded | not recorded | 0.0182 / not recorded |
| dense | 205 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| hybrid | 205 | not recorded | not recorded | not recorded | not recorded |
| grep | 205 | not recorded | not recorded | not recorded | 0.0021 / not recorded |
| graph | 205 | not recorded | not recorded | not recorded | 0.1797 / not recorded |
| graph_control | 205 | not recorded | not recorded | not recorded | 0.1558 / not recorded |
| headsup | 205 | not recorded | not recorded | not recorded | not recorded |
| headsup_control | 205 | not recorded | not recorded | not recorded | not recorded |
| oracle | 205 | not recorded | not recorded | not recorded | not recorded |

### sqlite_abl

Source `eval/results/layer1_sqlite_abl.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 205 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| bm25 | 205 | not recorded | not recorded | not recorded | 0.0366 / not recorded |
| dense | 205 | not recorded | not recorded | not recorded | 0.0002 / not recorded |
| hybrid | 205 | not recorded | not recorded | not recorded | not recorded |
| grep | 205 | not recorded | not recorded | not recorded | 0.0032 / not recorded |
| graph | 205 | not recorded | not recorded | not recorded | 0.1324 / not recorded |
| graph_control | 205 | not recorded | not recorded | not recorded | 0.0549 / not recorded |
| headsup | 205 | not recorded | not recorded | not recorded | not recorded |
| v2_pop | 205 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat | 205 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flatpop | 205 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat_control | 205 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| headsup_control | 205 | not recorded | not recorded | not recorded | not recorded |
| oracle | 205 | not recorded | not recorded | not recorded | not recorded |

### sqlite_v2dev

Source `eval/results/layer1_sqlite_v2dev.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 205 | not recorded | not recorded | not recorded | 0 / not recorded |
| bm25 | 205 | not recorded | not recorded | not recorded | 0.0195 / not recorded |
| dense | 205 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| hybrid | 205 | not recorded | not recorded | not recorded | not recorded |
| grep | 205 | not recorded | not recorded | not recorded | 0.0022 / not recorded |
| graph | 205 | not recorded | not recorded | not recorded | 0.0643 / not recorded |
| graph_control | 205 | not recorded | not recorded | not recorded | 0.0292 / not recorded |
| headsup | 205 | not recorded | not recorded | not recorded | not recorded |
| v2_pop | 205 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flat | 205 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| v2_flatpop | 205 | not recorded | not recorded | not recorded | fusion of timed arms, not timed |
| headsup_control | 205 | not recorded | not recorded | not recorded | not recorded |
| oracle | 205 | not recorded | not recorded | not recorded | not recorded |

### sqlite_v2fix

Source `eval/results/layer1_sqlite_v2fix.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| popularity | 205 | not recorded | not recorded | not recorded | 0 / not recorded |
| bm25 | 205 | not recorded | not recorded | not recorded | 0.0189 / not recorded |
| dense | 205 | not recorded | not recorded | not recorded | 0.0001 / not recorded |
| hybrid | 205 | not recorded | not recorded | not recorded | not recorded |
| grep | 205 | not recorded | not recorded | not recorded | 0.0021 / not recorded |
| graph | 205 | not recorded | not recorded | not recorded | 0.2426 / not recorded |
| graph_control | 205 | not recorded | not recorded | not recorded | 0.191 / not recorded |
| headsup | 205 | not recorded | not recorded | not recorded | not recorded |
| headsup_control | 205 | not recorded | not recorded | not recorded | not recorded |
| oracle | 205 | not recorded | not recorded | not recorded | not recorded |

## Layer 2, STALE

For 12 questions the median averages the sixth and seventh times. The pilot summary uses the seventh time alone.

### Saved patch runs

Source `eval/layer2/runs.jsonl`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| blind | 12 | not recorded | not recorded | 56.5 / 519 | not recorded |
| vector | 12 | not recorded | not recorded | 241 / 543 | not recorded |
| headsup | 12 | not recorded | not recorded | 132 / 573 | not recorded |

## Layer 3

The rank logs time both graph arms together. Total time includes indexing and graph loading. No separate timer was saved for combined rankings.

### Dev

Source `eval/results/swebench_dev_sqlite_per_instance.jsonl`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| bm25 | 2 | not recorded | not recorded | not recorded | 0.571 / 0.578 |
| dense | 2 | not recorded | not recorded | not recorded | 148.853 / 175.245 |
| hybrid | 2 | not recorded | not recorded | not recorded | not recorded |
| graph | 2 | not recorded | not recorded | not recorded | not recorded |
| graph_control | 2 | not recorded | not recorded | not recorded | not recorded |
| headsup | 2 | not recorded | not recorded | not recorded | not recorded |
| headsup_control | 2 | not recorded | not recorded | not recorded | not recorded |
| graph + graph_control together | 2 | not recorded | not recorded | not recorded | 1.796 / 2.271 |
| All arms including setup | 2 | not recorded | not recorded | 316.05 / 339.2 | not recorded |

### Lite

Source `eval/results/swebench_sqlite_per_instance.jsonl`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| bm25 | 29 | not recorded | not recorded | not recorded | 0.656 / 1.664 |
| dense | 29 | not recorded | not recorded | not recorded | 21.265 / 178.578 |
| hybrid | 29 | not recorded | not recorded | not recorded | not recorded |
| graph | 29 | not recorded | not recorded | not recorded | not recorded |
| graph_control | 29 | not recorded | not recorded | not recorded | not recorded |
| headsup | 29 | not recorded | not recorded | not recorded | not recorded |
| headsup_control | 29 | not recorded | not recorded | not recorded | not recorded |
| graph + graph_control together | 29 | not recorded | not recorded | not recorded | 1.759 / 5.085 |
| All arms including setup | 29 | not recorded | not recorded | 80 / 268.4 | not recorded |

## Layers 4 and 5

Retrieval uses matching issue IDs in `eval/layer4/gold_<split>_sqlite/*.json` when present. Vector measures ranking and packing. HeadsUp measures graph context construction after ranking and anchor selection. These timers cover different stages and exclude indexing. Both models reuse the same contexts. Dev records the last graph share tried.

### Layer 4, dev

Source `eval/layer4/runs_dev_sqlite.jsonl`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| vector (gpt-6.1-sol) | 2 | 29007 / 29011 | 74 / 82 | 11.75 / 11.9 | 0.3 / 0.37 |
| headsup (gpt-6.1-sol) | 2 | 28977 / 28992 | 74 / 82 | 12.2 / 12.5 | 0.4 / 0.7 |

### Layer 4, lite

Source `eval/layer4/runs_lite_sqlite.jsonl`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| vector (gpt-6.1-sol) | 114 | 29164 / 29661 | 47 / 142 | 6.4 / 10.5 | 0.625 / 1.54 |
| headsup (gpt-6.1-sol) | 114 | 29149 / 29628 | 48 / 109 | 6.7 / 10.8 | 0.045 / 0.12 |
| no_edges (gpt-6.1-sol) | 114 | 29165 / 29660 | 47.5 / 151 | 6.85 / 11.4 | not recorded |
| issue_only (gpt-6.1-sol) | 114 | 21223.5 / 21692 | 84.5 / 228 | 7.35 / 11.7 | not recorded |

### Layer 4, lite (astra)

Source `eval/layer4/runs_lite_sqlite_astra.jsonl`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| headsup (gpt-6.3-astra) | 114 | 28225 / 28724 | 65 / 264 | 7 / 18.6 | 0.045 / 0.12 |
| vector (gpt-6.3-astra) | 114 | 28234.5 / 28727 | 61 / 209 | 7.45 / 16.4 | 0.625 / 1.54 |

### Layer 5, sgloc

Source `eval/layer4/runs_sgloc_sqlite.jsonl`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| headsup (gpt-6.1-sol) | 425 | 29592 / 30138 | 119 / 200 | 7.7 / 10.6 | 0.06 / 0.17 |
| vector (gpt-6.1-sol) | 425 | 29612 / 30142 | 113 / 194 | 7.8 / 10.5 | 0.27 / 0.45 |
| no_edges (gpt-6.1-sol) | 425 | 29589 / 30121 | 113 / 195 | 7.4 / 10.6 | not recorded |
| issue_only (gpt-6.1-sol) | 425 | 21636 / 22169 | 119 / 221 | 7.9 / 11.6 | not recorded |

## layer6_cceval

Source `eval/results/layer6_cceval.json`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| vector | not recorded | 22042 / not recorded | not recorded | 6.3 / not recorded | not recorded |
| headsup | not recorded | 22048 / not recorded | not recorded | 5.9 / not recorded | not recorded |
| none | not recorded | 21356 / not recorded | not recorded | 6.4 / not recorded | not recorded |
| graph_only | not recorded | 21802 / not recorded | not recorded | 6.2 / not recorded | not recorded |
| headsup_noedges | not recorded | 22042 / not recorded | not recorded | 13.3 / not recorded | not recorded |

Refresh this snapshot with `python scripts/cost_table.py`.
