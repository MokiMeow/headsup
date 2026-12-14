# Cost and latency from saved runs

For Layers 1 to 5, each timing or token cell shows **median / p90**. The p90 is the observation at rank ceil(0.90 x n), counting from one. A smaller n in a cell counts only questions with that measurement. Recorded zeros can reflect rounding.

Question counts describe this snapshot, including partial runs. Input tokens include cached tokens. Retry totals include both attempts when recorded. Seconds per question use the saved run timer. Retrieval is shown separately. The logs contain no dollar charges.

## Layer 1

The summaries give retrieval p50 in milliseconds, converted here to seconds. The per-query files contain scores only. A p95 cannot supply a p90. Hybrid, HeadsUp, its control and the oracle use untimed placeholders.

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
| vector (gpt-6.1-sol) | 62 | 29164 / 29710 | 48 / 117 | 6.2 / 8.2 | 0.495 / 1.52 |
| headsup (gpt-6.1-sol) | 62 | 29145 / 29757 | 50 / 103 | 6.2 / 11 | 0.03 / 0.07 |
| no_edges (gpt-6.1-sol) | 62 | 29171 / 29739 | 48 / 113 | 6.55 / 10.4 | not recorded |
| issue_only (gpt-6.1-sol) | 62 | 21217.5 / 21749 | 90.5 / 182 | 7.1 / 10.2 | not recorded |

### Layer 4, lite (astra)

Source `eval/layer4/runs_lite_sqlite_astra.jsonl`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| headsup (gpt-6.3-astra) | 62 | 28214 / 28820 | 67 / 165 | 7 / 18.6 | 0.03 / 0.07 |
| vector (gpt-6.3-astra) | 62 | 28235.5 / 28785 | 64.5 / 157 | 7.7 / 16 | 0.495 / 1.52 |

### Layer 5, sgloc

Source `eval/layer4/runs_sgloc_sqlite.jsonl`

| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |
|---|---:|---:|---:|---:|---:|
| headsup (gpt-6.1-sol) | 147 | 29686 / 30313 | 87 / 168 | 7.1 / 9.8 | 0.04 / 0.09 |
| vector (gpt-6.1-sol) | 147 | 29705 / 30348 | 83 / 163 | 7.2 / 10.4 | 0.22 / 0.37 |
| no_edges (gpt-6.1-sol) | 147 | 29702 / 30341 | 87 / 163 | 6.8 / 10.1 | not recorded |
| issue_only (gpt-6.1-sol) | 147 | 21733 / 22394 | 105 / 206 | 7.3 / 11.2 | not recorded |

Refresh this snapshot with `python scripts/cost_table.py`.

## Layer 6

The [saved report](../eval/results/layer6_cceval.json) uses the higher middle value for each median across 400 tasks. The last column averages the two middle input counts from the [run log](../eval/layer6/runs_test.jsonl). We assume no dollar prices.

| Arm | Report median input tokens | Report median seconds | Median input tokens from log |
|---|---:|---:|---:|
| `vector` | 22,042 | 6.3 | 22,041.5 |
| `headsup` | 22,048 | 5.9 | 22,044.5 |
| `none` | 21,356 | 6.4 | 21,350.5 |
| `graph_only` | 21,802 | 6.2 | 21,800.5 |
| `headsup_noedges` | 22,042 | 13.3 | 22,039.5 |

HeadsUp caps cross-file context at the vector context's token count on each task. The table counts the whole input.

Graph-context construction on SQLite took 4 ms at the median and 13 ms at p95. This excludes loading declarations and vector retrieval. On the 50 parity tasks, HydraDB retrieval took 18.5 ms at the median and 131 ms at p95. On this laptop, indexing a repository snapshot took a median of about 1 s on SQLite and about 59 s on HydraDB.
