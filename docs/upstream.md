# Making SelfGraph and HydraDB faster: what we changed upstream, and what we found

HeadsUp runs on SelfGraph and HydraDB, so their speed is HeadsUp's speed. Profiling our own runs found three
problems in the stack itself. Two are fixed as SelfGraph patches, written against SelfGraph's current `main`
(c727aca6) with SelfGraph's own test suite. The third is a HydraDB behaviour, measured and written up for the
maintainers. Both patches are filed as SelfGraph issues [#1631](https://github.com/hydra-db/selfgraph/issues/1631) and
[#1632](https://github.com/hydra-db/selfgraph/issues/1632); SelfGraph's rules open the PRs after a maintainer approves the issue.

## Result: SelfGraph's own `graph.search`, about 10x faster (9.7x), identical results

Measured on SelfGraph `main` (c727aca6) with nothing from HeadsUp loaded: 120 searches (PR titles as queries, entity
types Function/Class/Method, k=20) over a copy of the indexed pydantic graph, each state in a fresh git worktree and
a fresh process. Results compared hit for hit, score for score against `main`.

| SelfGraph `main` | Median per search | p95 | Speedup | Same hits and scores |
|---|---:|---:|---:|---|
| as released | 74.0 ms | 83.6 ms | 1.0x | |
| + patch 1 (label scan) | 27.0 ms | 35.4 ms | 2.7x | yes, 120 / 120 |
| + patches 1 and 2 (seed tables) | **7.6 ms** | 17.1 ms | **9.7x** | yes, 120 / 120 |

Reproduce: `python scripts/bench_upstream_scan.py --selfgraph-git <a SelfGraph clone> --graph data/l1_pydantic.sqlite
--ns l1_pydantic --prs data/l1_pydantic/prs.jsonl`. It applies the patch files in [docs/upstream/](upstream/) to
fresh worktrees and writes [eval/results/upstream_search_speed.json](../eval/results/upstream_search_speed.json).
An earlier, unrecorded run on the same graph measured 242 ms to 9.3 ms while the machine was short of memory; the
recorded numbers above replace it. A second reviewer measured patch 2 alone at 56.9 ms (from 76.8 ms): most of
the first cost is the write-generation read that patch 1 fixes.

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

## Finding: on HydraDB, one Evidence read dominates code indexing (already being fixed upstream)

Indexing code into HydraDB is far slower than into SQLite (black: 5.5 s on SQLite in the fetch run, 14.9 s with
the per-query profiler attached; a 20-file slice of black took 120 s on HydraDB). `scripts/profile_hydra_index.py`
times every query during `code.index`:

| Query shape (SelfGraph, HydraDB store) | Calls | Time | Share |
|---|---:|---:|---:|
| `MATCH (n:Evidence) WHERE ... n.target_id IN $in0 ...` | 7 | 91.7 s | 77% |
| `MATCH (a)-[r:RELATES]->() WHERE r.sid IN $sids ...` | 18 | 6.4 s | 5% |
| everything else | 290 | 7.2 s | 6% |

The same read with 40 targets, run after indexing had finished, took 0.12 s. We did not isolate why it is slow
during indexing (write load, plan choice or result size); the profile only shows where the time goes.

**This is already known upstream.** SelfGraph [#1508](https://github.com/hydra-db/selfgraph/issues/1508) reports
HydraDB ingestion slowing as the graph grows, with this Evidence `target_id` read in its diagnosis, and open
[PR #1551](https://github.com/hydra-db/selfgraph/pull/1551) profiles the same query (72% of insertion time) and
replaces it with equality seeks. We did not discover this bottleneck. The only new data we could add is a second
workload (`code.index` rather than `insert.text`) with the same signature, posted as a comment on #1508 if the
user approves. A separate HydraDB issue for a store that refused writes after an out-of-memory kill was drafted
and then dropped: HydraDB [#318](https://github.com/hydra-db/hydradb/issues/318) and merged
[PR #391](https://github.com/hydra-db/hydradb/pull/391) already cover it.

**Duplicate check for the two SelfGraph patches.** No existing issue or PR covers either one (closest: #1054/#1055
and #1415 fixed other SQLite reads; #1056/#1057 added the seed index these tables build on; #1598 is the separate
`as_of` path). Checked by us and independently by a second reviewer against open and closed issues and PRs. Before
either is proposed, SelfGraph's rules need an issue first with maintainer approval, a PR body in their template
(including its AI Assistance section) and a passing precheck; the narration comments its precheck flags are fixed
in the patch files.

Also found and fixed earlier in this project (branch `fix/...` in `vendor/selfgraph-pr`, written with a second
model): a SelfGraph paging bug, with tests. And reported from our runs: a HydraDB store that refused writes after an
out-of-memory kill (`docs/judges-faq.md`).
