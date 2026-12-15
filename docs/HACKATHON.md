# Prove It: the HydraDB Hackathon, criterion by criterion

Launch film (2:40): https://headsup-graph.vercel.app/headsup-film.mp4 · Live demo: https://headsup-graph.vercel.app

Each requirement of the brief, and the file in this repository that answers it.

## The rule: build on HydraDB, with SelfGraph turning text into the graph

| Requirement | Evidence |
|---|---|
| HydraDB is the graph database | `headsup/store.py` (`HydraDBStore`), [`docs/hydradb.md`](hydradb.md) (one Docker command), `--store hydradb` on every entry point |
| SelfGraph turns text into the graph | PR titles, bodies and owners enter through `insert.text(facts=..., event_time=...)` as `Change` entities ([`scripts/ingest_changes.py`](../scripts/ingest_changes.py)); code through `code.index()` |
| Same results on HydraDB | 50 of 50 CrossCodeEval contexts byte-identical to SQLite ([`eval/results/layer6_hydradb_parity.json`](../eval/results/layer6_hydradb_parity.json)); Layer 1 recall@5 30.82% on both ([`eval/RESULTS.md`](../eval/RESULTS.md)) |

From the root of a clean clone, run the read-only parity check with Python alone.

```sh
python scripts/parity.py --check
```

It checks both stores' SHA-256 hashes for the first 50 test tasks against the
[context manifest](../eval/results/layer6_context_manifest.json). It also hashes any local contexts it finds.
No setup or running HydraDB node is needed.

## The bar

| Requirement | Evidence |
|---|---|
| A public benchmark with real documents, gold answers and an official test split | CrossCodeEval official Python test set, [400 tasks](../data/cceval/test400.json), 211 real repositories, gold completions. [`scripts/fetch_data.py`](../scripts/fetch_data.py) pins the revision and SHA-256 hashes of the archive and Python inputs. |
| Beat vector RAG on the same text with the same LLM | 49.0% vs 39.5% exact match against the benchmark's own released vector RAG, same model, context capped at the vector context's token count per task: +9.5 points, 95% CI +5.8 to +13.3, McNemar p < 0.0001 ([README](../README.md#layer-6-headline-crosscodeeval-graph-rag-beats-the-official-vector-rag)) |
| Report accuracy | Exact match, edit similarity, identifier match per arm; recall, precision, nDCG, MRR for change retrieval |
| Report cost and latency per question | Input/output tokens and seconds per question for every arm, median and p90 ([`docs/cost.md`](cost.md)); graph retrieval 4 ms median, 13 ms p95 |
| `make eval` reruns every number | `make eval` replays saved runs and [`scripts/verify_results.py`](../scripts/verify_results.py) rechecks the published numbers (1,430 checks with the local benchmark contexts, 280 from a fresh clone), exiting non-zero on any difference. `make eval-fresh-l6` reruns the 2,000 model calls |
| Every answer shows its path and its sources | Each briefing item names its PR, owner, date and the call path (`find_path`) that links it to the task ([`headsup/brief.py`](../headsup/brief.py)); agent context labels each block with the file it came from |

## Engineering

| Judges look for | Evidence |
|---|---|
| Real gain over a fair RAG baseline | The baseline is the benchmark authors' own retrieval, used as released. Fairness controls on bug localization (SWE-bench Lite Django, SelfGraph issues) show it is strong |
| A graph doing work a vector index couldn't | Declaration lookup through the code graph's entity index (which file defines a name, class members, import resolution) drives the +9.5; ablations separate it from the edge walk. On Sentry, walking call edges adds a significant +2.4 recall@5. The live scan finds 22 PR pairs linked only by a call path, with no shared file |
| Numbers we can rerun | Preregistered protocols committed before each run ([`eval/PREREG*.md`](../eval)), pinned inputs, saved raw runs, 54 tests, CI |
| Held-out generalization | v2 ranking chosen on Django and pytest, scored once on black, pydantic and Sentry ([`eval/PREREG_L1_MULTI.md`](../eval/PREREG_L1_MULTI.md)) |
| Engineering depth | Briefings 39.9x faster with identical output ([`docs/speed.md`](speed.md)); two SelfGraph performance patches, 9.7x faster search, filed as [selfgraph#1631](https://github.com/hydra-db/selfgraph/issues/1631) and [#1632](https://github.com/hydra-db/selfgraph/issues/1632), approved by a maintainer, PRs [#1637](https://github.com/hydra-db/selfgraph/pull/1637) and [#1638](https://github.com/hydra-db/selfgraph/pull/1638) (Python and TypeScript), both merged |

Second model family: the same 400 tasks with gpt-6.3-astra give HeadsUp 51.5% vs vector 42.3%, +9.3 points (95% CI +5.5 to +13.3), 52 wins vs 15 losses, p = 6.5e-6 ([`eval/PREREG_CCEVAL_MODEL2.md`](../eval/PREREG_CCEVAL_MODEL2.md), [`eval/results/layer6_cceval_gpt_63_astra.json`](../eval/results/layer6_cceval_gpt_63_astra.json)).

## Go-to-market

| Judges look for | Evidence |
|---|---|
| Who in this industry needs it | Engineering organisations where several teams and their coding agents change one codebase: monorepos, platform teams, agent-heavy orgs ([`docs/business.md`](business.md)) |
| Early interest | After a demo, a senior engineer at Infosys said their team should adopt this internally; engineers at Cloudflare and Amazon recognised the problem from their own teams |
| Would they pay | A [$2,000 two-week pilot](business.md) benchmarks agent context on the buyer's repository. The proposed managed deployment costs $10 per developer per month. The MIT MCP server remains free to self-host. |
| Does it fit how they work | CLI, MCP server for any agent, Claude Code hook, web UI; runs on any git repo ([`scripts/own_repo.py`](../scripts/own_repo.py)) |

## What would be lost without HydraDB and SelfGraph

Without the graph, an agent's context comes from text similarity only: it cannot ask which file defines `coord`, which
methods a base class adds, or which open PR calls the function a ticket changes. Those questions are graph lookups,
and they are where the +9.5 points and the 22 hidden PR pairs come from. HydraDB lets one shared graph serve every
developer and agent in the organisation instead of one laptop.
