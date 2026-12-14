# Making SelfGraph and HydraDB faster: what we changed upstream, and what we found

HeadsUp runs on SelfGraph and HydraDB, so their speed is HeadsUp's speed. Profiling our own runs found three
problems in the stack itself. Two are fixed as SelfGraph patches, written against SelfGraph's current `main`
(c727aca6) with SelfGraph's own test suite. The third is a HydraDB behaviour, measured and written up for the
maintainers. None of these patches is submitted yet; both are on local branches in `vendor/selfgraph-perf`.

## Result: SelfGraph's own `graph.search`, 10x faster, identical results

Measured on SelfGraph `main` (c727aca6) with nothing from HeadsUp loaded: 120 searches (PR titles as queries, entity
types Function/Class/Method, k=20) over a copy of the indexed pydantic graph, each state in a fresh git worktree and
a fresh process. Results compared hit for hit, score for score against `main`.

| SelfGraph `main` | Median per search | p95 | Speedup | Same hits and scores |
|---|---:|---:|---:|---|
| as released | 74.3 ms | 83.4 ms | 1.0x | |
| + patch 1 (label scan) | 26.7 ms | 35.5 ms | 2.8x | yes, 120 / 120 |
| + patches 1 and 2 (seed tables) | **7.4 ms** | 16.5 ms | **10.0x** | yes, 120 / 120 |

Reproduce: `python scripts/bench_upstream_scan.py --selfgraph-git <a SelfGraph clone> --graph data/l1_pydantic.sqlite
--ns l1_pydantic --prs data/l1_pydantic/prs.jsonl`. It applies the patch files in [docs/upstream/](upstream/) to
fresh worktrees and writes [eval/results/upstream_search_speed.json](../eval/results/upstream_search_speed.json).
An earlier, unrecorded run on the same graph measured 242 ms to 9.3 ms while the machine was short of memory; the
recorded numbers above replace it.

### Patch 1: `perf(sqlite): read plain label scans through nodes_label` (branch `perf/sqlite-label-scan`)
Every search reads the 16 `WriteGeneration` nodes that say whether the search index is still valid. SQLite answered
that from the primary key `(ns, id)` because it already yields id order, and filtered by label row by row: 95 ms
on a 139,749-node graph for 16 rows. The fix adds `INDEXED BY nodes_label` to plain label scans, as the store already
does for its `target_id` and `source_id` indexes. New test: `test_sqlite_label_scans_read_the_label_index`
(fails before, passes after).

### Patch 2: `perf(search): score seeds through per-index postings` (branch `perf/seed-scan`)
`retrieval._index_scores` walked every seeding document per query. The new `selfgraph/_seedscan.py` builds, once per
seed index, stem postings, a whole-name table and a NUL-joined text with offsets (substring hits via `str.find`),
and `search` passes its type filter as `TypeKeep` so it is decided once per type instead of once per entity. Scores
come from the same functions in the same order. New test: `tests/test_seed_scan_tables.py` compares 200 random
queries (with no filter, a type filter and an arbitrary filter) against the entry loop, plus a `graph.search`
comparison. SelfGraph's search, retrieve and seed-index tests pass (88 passed); the one failure,
`test_search_reads_the_graph_as_of_a_time_and_skips_replaced_passages`, fails the same way without the patch on
this Windows machine.

## Finding: HydraDB indexing time is one read waiting on writes

Indexing code into HydraDB is far slower than into SQLite (black: 5.5 s on SQLite in the fetch run, 14.9 s with
the per-query profiler attached; a 20-file slice of black took 120 s on HydraDB). `scripts/profile_hydra_index.py` times every query during `code.index`:

| Query shape (SelfGraph, HydraDB store) | Calls | Time | Share |
|---|---:|---:|---:|
| `MATCH (n:Evidence) WHERE ... n.target_id IN $in0 ...` | 7 | 91.7 s | 77% |
| `MATCH (a)-[r:RELATES]->() WHERE r.sid IN $sids ...` | 18 | 6.4 s | 5% |
| everything else | 290 | 7.2 s | 6% |

The same Evidence read with 40 targets, run against the same server once writes had finished, takes 0.12 s. So it
is not the query alone: the read is slow while writes are in flight, about 13 s per call. We have not isolated
the cause inside HydraDB; it is consistent with HydraDB's documented design, where readers apply the visible write-ahead-log tail on top of the indexed base
while indexers catch up. Rewriting the `IN` filter as `UNWIND` + equality seek is not possible yet (HydraDB 0.5 row
execution supports MATCH/WITH followed by RETURN). Suggested upstream directions: batch SelfGraph's evidence reads
for a whole `code.index` call instead of per file, or let HydraDB serve property-index seeks on rows still in the
WAL tail. This is reported as a measurement, not fixed here.

**Not a duplicate, by design.** Before writing anything upstream we searched both repositories' issues and open PRs.
The two SelfGraph patches have no existing issue or PR (closest: #1054 and #1415, closed, fixed other SQLite reads;
#1056, closed, added the seed index these tables build on; #1598, open, is the separate `as_of` path). The HydraDB
slowdown is already reported in general terms by SelfGraph
[#1508](https://github.com/hydra-db/selfgraph/issues/1508) (insert.text on HydraDB slows as the graph grows) and
HydraDB [#437](https://github.com/hydra-db/hydradb/issues/437) (indexer lag degrades queries), so our measurement
belongs there as added evidence (which read, how much of the time, at rest vs during writes), not as a new issue.

Also found and fixed earlier in this project (branch `fix/...` in `vendor/selfgraph-pr`, written with a second
model): a SelfGraph paging bug, with tests. And reported from our runs: a HydraDB store that refused writes after an
out-of-memory kill (`docs/judges-faq.md`).
