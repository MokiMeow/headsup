# Speed: briefings 40x faster, cold start 7.6x faster, same output

Two numbers matter. How long a briefing takes once the graph is loaded (a server, the MCP tool, the web UI), and how long
a fresh process takes to answer (the CLI, and the Claude Code hook, which starts a new process for every prompt).
Both are measured on the Django graph (30,791 entities, 205 changes), and both keep every one of the 205 benchmark
briefings identical to the original: same changes, same order, same tiers, same labels, same explanation text.

| | Before | After | Speedup | Briefings identical |
|---|---:|---:|---:|---:|
| Briefing, graph loaded (median) | 526 ms | **13.2 ms** | **39.9x** | 205 / 205 |
| Briefing, graph loaded (p95) | 699 ms | 39.9 ms | 17.5x | |
| Fresh process to answer (CLI; empty vs saved snapshot) | 10.8 s | **1.4 s** | **7.6x** | 205 / 205 |

Sources: `scripts/bench_briefing.py` (`eval/results/briefing_speed_sqlite.json`) and `scripts/bench_startup.py`
(`eval/results/startup_sqlite.json`). Each briefing configuration runs on a fresh connection, warmed once over all 205
tasks. The laptop was running other jobs; repeated runs of the same code varied by about 20%.

## Briefing, step by step

| Step | Median | p95 | Speedup |
|---|---:|---:|---:|
| original | 526 ms | 699 ms | 1.0x |
| + in-memory call paths | 180 ms | 260 ms | 2.9x |
| + SQLite planner hint | 81 ms | 167 ms | 6.5x |
| + exact fast seed scan | **13.2 ms** | 39.9 ms | **39.9x** |

Found by profiling (`scripts/profile_brief.py`, cProfile plus per-SQL timing), one cause at a time, largest first.

### 1. N+1 path queries (`headsup/brief.py`, `headsup/codegraph.py`)
To explain why a change reaches a task, the briefing asked SelfGraph `find_path` for every (task symbol, changed
symbol) pair: about 55 queries per briefing. `CodeGraph.load_edges()` now reads the 11,246 current CALLS, CONSTRUCTS
and EXTENDS edges once, and one breadth-first search per task symbol covers every target, with the same edge types, both
directions and the same 3-step limit. The explanation step went from about 350 ms to about 2 ms.
`scripts/check_fastpath.py` compares both paths on all 205 tasks. Its first version differed on 21 briefings (a task
symbol that is itself the changed symbol got a path instead of a direct match); that was fixed before any number was
reported.

### 2. A query on the wrong index (`headsup/store.py`)
Every `graph.search` reads the 16 `WriteGeneration` nodes that tell SelfGraph whether its search index is still
valid. SQLite served that read from the primary key `(ns, id)`, because it already gives id order, and filtered the label
row by row across all 139,749 nodes: 95 ms for 16 rows. The `(label, ns, id)` index that answers it in 0.03 ms already
exists. `hint_label_scans()` adds `INDEXED BY nodes_label` to that one query shape, as SelfGraph already does for its
`target_id` and `source_id` indexes. Same rows (`tests/test_store_hint.py`). `ANALYZE` alone does not change the plan.
The same fix is prepared for SelfGraph itself (local branch `perf/sqlite-label-scan`, with a regression test that fails
before the fix and passes after; not submitted).

### 3. Search scored every entity in Python, every time (`headsup/fastseed.py`)
SelfGraph's seed scan walked all 30,791 entries per query: a type filter that normalises the type string each time, a
stem lookup and a substring test per query term, then BM25 for each match. `fastseed`, built once per seed index:
- postings from stem to entries, and a name table, so only entries that can score are touched;
- all texts joined into one string, so a term's substring hits come from `str.find` in C, one jump per matching entry;
- each term's hit list kept across queries (task texts reuse the same words), counted with one `Counter.update`;
- the type filter evaluated once per type, only for SelfGraph search's own `lambda e: key(e.type) in wanted`
  (recognised by its code object); any other filter runs per entry, as before;
- the per-entry divisor computed once with SelfGraph's own `_score_log`.
Scores use SelfGraph's own functions in the same order on the same candidates, so the floats are identical.
`scripts/check_fast_seed.py` compares every (entity, score) pair on 210 real search calls and five edge cases, with
float equality; `tests/test_speed_exact.py` repeats that on a small graph and through `graph.search`.

## Fresh process: the snapshot (`headsup/snapshot.py`)
A new process rebuilt everything before its first briefing: name and file tables, change pool, call edges and
SelfGraph's seed index, about 9 s. `prepared()` saves them once, tagged with SelfGraph's write-generation token for
the namespace (the token SelfGraph itself uses to invalidate its search cache; any write changes it). The next process
reads the token and, when it matches, loads the saved structures in 0.5 s instead. A write to the graph makes the next
start rebuild (`tests/test_snapshot.py`). The snapshot is a local pickle under `data/cache/`, written and read only by
this tool.

## What is not faster, or not measured
- The first briefing of a process still builds `fastseed`'s tables and SelfGraph's neighbour cache (about 0.1 s).
- Building the snapshot (the first start after any write) still takes the full 9 to 11 s.
- Indexing a repository (`code.index`) is SelfGraph's code and is unchanged: pytest's 250-PR replication indexed in 16 s.
- HydraDB: fixes 1, 3 (where a local seed index exists) and the snapshot apply; fix 2 is SQLite-specific. HydraDB
  briefings were not re-benchmarked.
- No scored benchmark number moves: the Django Layer 1 rerun with these changes matches the recorded run 2 on all 205
  queries in every arm.
