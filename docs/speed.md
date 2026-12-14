# Briefing speed: 612 ms to 48 ms, same output

A pre-flight briefing on the Django graph (30,791 entities, 205 changes) took a median **612 ms**. It now takes
**48 ms**, **12.9x faster**, and all 205 benchmark briefings are identical to the original: same changes, same order,
same tiers, same labels, same explanation text. Measured by `python scripts/bench_briefing.py`
(`eval/results/briefing_speed_sqlite.json`), each configuration on a fresh connection, warmed once over all 205 tasks.
The laptop was running other jobs during the run; an earlier run on the same code measured 533 ms to 52 ms (10.3x).

| Step | Median | p95 | Speedup | Identical briefings |
|---|---:|---:|---:|---:|
| original | 612 ms | 1,979 ms | 1.0x | 205 / 205 |
| + in-memory call paths | 204 ms | 739 ms | 3.0x | 205 / 205 |
| + SQLite planner hint | 82 ms | 162 ms | 7.5x | 205 / 205 |
| + exact fast seed scan | **48 ms** | 190 ms | **12.9x** | 205 / 205 |

## What was slow, and the three fixes

Found by profiling (`scripts/profile_brief.py`), one at a time, largest first.

### 1. N+1 path queries (`headsup/brief.py`, `headsup/codegraph.py`)
To explain why a change reaches a task, the briefing asked SelfGraph `find_path` for every (task symbol, changed
symbol) pair: about 55 queries per briefing. Now `CodeGraph.load_edges()` reads the 11,246 current CALLS, CONSTRUCTS and
EXTENDS edges once (under a second at startup) and one breadth-first search per task symbol covers every target, with
the same edge types, both directions and the same 3-step limit. The explanation step went from about 350 ms to about
2 ms. `scripts/check_fastpath.py` compares both paths on all 205 tasks; the first version differed on 21 briefings
(a task symbol that is itself the changed symbol got a path instead of a direct match), which was fixed before any
number was reported.

### 2. A query that used the wrong index (`headsup/store.py`)
Every `graph.search` reads the 16 `WriteGeneration` nodes that tell SelfGraph whether its cached search index is still
valid. SQLite's planner served that read from the primary key `(ns, id)`, because it already gives id order, and
filtered the label row by row across all 139,749 nodes of the namespace: 95 ms for 16 rows. The `(label, ns, id)` index
that answers it in 0.03 ms already exists. `hint_label_scans()` adds `INDEXED BY nodes_label` to that one query
shape, the way SelfGraph already pins its `target_id` and `source_id` indexes. Same SQL, same rows
(`tests/test_store_hint.py`); `ANALYZE` alone does not change the plan. The same fix is prepared for SelfGraph itself
(branch `perf/sqlite-label-scan`, with a regression test that fails before the fix and passes after; not yet submitted).

### 3. A Python loop over every entity per search (`headsup/fastseed.py`)
SelfGraph's seed scan scores every indexed entity in Python for every query: a type filter (which normalises the type
string 30,791 times), a stem lookup per term and a substring test per term. `fastseed` builds, once per seed index,
postings from stem to entities, a name table, and all texts joined into one string so substring hits come from
`str.find` in C. The type filter is evaluated once per type instead of once per entity, but only for SelfGraph
search's own `lambda e: key(e.type) in wanted`, recognised by its code object; any other filter runs per entity as
before. Scores are computed by SelfGraph's own functions on the same candidates, so the floats are identical:
`scripts/check_fast_seed.py` compares every (entity, score) pair on 210 real search calls and five edge cases, exactly,
and `tests/test_speed_exact.py` repeats that on a small graph and through `graph.search`.

## What is not faster
- Startup: loading the graph (about 5 s) and the edges (about 1 s) is unchanged. A server or MCP process pays it once.
- HydraDB: fixes 1 and 3 apply (3 only where the store builds a local seed index); fix 2 is SQLite-specific.
  HydraDB briefings were not re-benchmarked.
- The scored benchmark numbers do not move: the Django Layer 1 rerun with all three fixes matches the recorded run 2
  on all 205 queries in every arm.
