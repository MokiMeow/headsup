# HeadsUp

**Know what other teams changed before you change it.**

Before you or your coding agent start a task, HeadsUp tells you which recent or still-open changes by other
teams reach the code the task will touch, directly or through the call graph. Every item names the change,
its owner, its date, and why it is there: a graph path when one exists, otherwise the shared file or
text match, labelled as such. It runs on a
[SelfGraph](https://github.com/hydra-db/selfgraph) code graph stored in [HydraDB](https://github.com/hydra-db/hydradb).
No LLM is called to build a briefing: once the graph is loaded, a briefing takes about 1 to 4 seconds.

**Headline result:** on the official CrossCodeEval test set (400 Python tasks), context chosen by the
SelfGraph code graph raises exact-match code completion from **39.5% with the benchmark's own vector RAG to
49.0%**, same LLM, same token budget (+9.5 points, 95% CI +5.8 to +13.3, 50 wins / 12 losses).
[Details](#layer-6-headline-crosscodeeval-official-test-set-same-llm-graph-rag-beats-the-official-vector-rag).

```
$ headsup brief "Add a text_preview(html, n) helper in django/utils/html.py, reusing strip_tags." --since 2025-09-01
1. [merged, 2025-11-19] utils team: Fixed #36737 -- Escaped C1 control characters in escapejs. (PR #20183)
   why it reaches your task: your task names django/utils/html.py, and this change edits that file
3. [merged, 2026-02-03] contrib/admin team: Fixed #36127 -- Fixed to display whitespace in object str in admin. (PR #19105)
   why it reaches your task: conditional_escape -> format_html -> get_deleted_objects.format_callback
Not found in the code graph: text_preview
```

## The problem
On a big product many teams change one codebase at once, and each of them now has AI agents writing code
fast. Nobody reads every other team's PRs. You come back after three days, pick up your ticket, and your
agent edits a helper another team renamed yesterday. Both PRs pass review alone; the merge breaks.
[STALE](https://arxiv.org/abs/2609.25396) measured the mechanism on constructed Django tasks: agents working
blind next to a teammate's renaming change broke the merged code in 97% of runs, and a note about the change
fixed most of them. (On mined real PR pairs STALE saw interference rarely, 1 in 834 runs; the constructed tier
shows what happens when two changes do meet, not how often they meet.)
HeadsUp is that "tell the agent" step, done automatically, before the work starts.

Who pays and why: [`docs/business.md`](docs/business.md).

## It finds real collisions today
Run read-only on **SelfGraph's own repository** (`python scripts/live_repo.py hydra-db/selfgraph`):
32 open PRs, 30 editing indexed source code, 15 authors. HeadsUp found **31 pairs of open PRs that overlap**:
8 edit the same function or method, 6 only the same file, and 17 edit declarations joined by a direct call
edge. **6 of those call-edge pairs share no source file** (4 distinct edges), so a file-overlap check would not
flag them. Each pair names both PRs, both authors and the exact edge (for example `check_settings` calls
`as_input`: PR #1439 changes one, PRs #1362 and #1455 the other). An overlap means "read the other PR first",
not a proven conflict; tests and docs are not indexed.
Full table: [`docs/live/hydra-db-selfgraph.md`](docs/live/hydra-db-selfgraph.md).

## How it uses SelfGraph and HydraDB
| HeadsUp needs | SelfGraph / HydraDB feature |
|---|---|
| A graph of the codebase | `code.index()` (incremental, per commit): Django, 869 files, 30,000+ entities, CALLS/CONSTRUCTS/EXTENDS/IMPORTS edges |
| Changes as first-class, citable facts | `insert.text(facts=..., event_time=..., replace_source=True)`: every PR is a `Change` entity with `TOUCHES` edges to the functions it edits, `OWNED_BY` its team, its text kept as the source |
| "What changed since I was away" | the event time on each `TOUCHES` relation (`--since`, MCP `since=`) |
| Map a ticket to real code | name index from `entities.iterate`, plus `search(kinds=["entity"])` |
| What a change can reach | `neighbors(depth, direction, types=[CALLS, CONSTRUCTS, EXTENDS])`, `code.impact()` |
| Explain every item | `find_path()` over call edges, shown in the briefing |
| One codebase, laptop or org server | `HydraDBStore` (Docker `hydradb:0.5.0`) for the shared graph, `SQLiteStore` on a laptop; same numbers on both |
| Agents ask for it themselves | MCP server (`preflight` tool) and a Claude Code `UserPromptSubmit` hook |

## Results
Every protocol was committed before its scored run: `eval/PREREG.md`, `eval/PREREG_LAYER2.md`,
`eval/PREREG_SWEBENCH.md`, `eval/PREREG_LAYER4.md`, `eval/PREREG_SGLOC.md`, `eval/PREREG_CCEVAL.md`.
Statistics are paired bootstrap, 10,000 resamples, plus exact McNemar.

### Layer 6 (headline): CrossCodeEval official test set, same LLM, graph RAG beats the official vector RAG
[CrossCodeEval](https://github.com/amazon-science/cceval) (NeurIPS 2023) asks a model to finish a line of
code that depends on definitions in other files of the repository. It ships its own vector retrieval
(OpenAI embeddings), which we use exactly as released. 400 Python test tasks (seeded sample, 211 repos),
gpt-6.1-sol, identical prompt, and **the HeadsUp context is capped at the official vector context's o200k
token count, task by task** (equal on 100 tasks, a few tokens smaller on the rest).

| Context | Exact match | Edit similarity | Identifier match | Median input tokens | Median seconds |
|---|---|---|---|---|---|
| none (in-file only) | 0.268 | 74.9 | 0.312 | 21,356 | 6.4 |
| official vector RAG | 0.395 | 80.7 | 0.438 | 22,042 | 6.3 |
| graph only | 0.428 | 82.0 | 0.470 | 21,802 | 6.2 |
| **HeadsUp (graph + vector)** | **0.490** | **84.4** | **0.535** | 22,048 | 5.9 |

- **HeadsUp vs official vector: +9.5 exact-match points (95% CI +5.8 to +13.3), 50 wins and 12 losses,
  McNemar p < 0.0001**; edit similarity +3.6 (CI +2.1 to +5.2). A 24% relative gain at equal token cost.
- Why it is the graph: half the budget goes to declarations the SelfGraph code graph resolves from the code
  before the cursor (the receiver's class and its members, the module after `mod.`, imported names, base
  classes via `EXTENDS`). The other half is the official vector context's top chunks. Graph-chosen
  declarations beat the vector retriever's lower-ranked half (HeadsUp vs graph only: +6.2, CI +2.5 to +10.0).
  Graph alone is already above vector (+3.3) but not significantly (CI -1.0 to +7.5).
- Robustness: with official-style comment removal the gain is the same (+9.5, CI +5.8 to +13.3); on the 272 test
  tasks from repositories never seen during design it is +8.1 (CI +3.7 to +12.5, 31 wins / 9 losses).
- What in the graph does the work (ablation, declared before it ran): turning off the one edge-traversal step
  (base classes via `EXTENDS`) changes only 27 of 400 contexts and leaves exact match unchanged (0.492 vs
  0.490, 9 wins / 10 losses). The gain comes from the graph's declaration index: which file defines which
  class or function, a class's members and attributes, and how each import resolves. A vector index stores
  text chunks and has none of these. Edge traversal matters for the change-awareness side (Layer 1, live run).
- Graph retrieval takes 4 ms per question at the median (13 ms at p95) after indexing (median index 0.5 s per repo on SQLite).
- Design was fixed on 100 separate dev tasks with a retrieval proxy and committed before any test task was
  built or any LLM call was made (`eval/PREREG_CCEVAL.md`, change log). The current file is never indexed.
- HydraDB: the same contexts rebuilt on HydraDB are byte-identical to SQLite on every task checked so far
  (`eval/layer6/ctx_test_hydradb/`, see "Limits").
- Rerun: `python eval/run_cceval.py report` (from saved runs) or `make eval`.

### Layers 4 and 5 (controls): bug localization, where the graph does not help
Same model, 8,000-token contexts, function recall@5. L4_L5_RESULTS

### Layer 1: which other PRs touch the same code? (STALE, 205 Django PRs, no LLM)
| Method | Recall@5 | Precision@5 | nDCG@10 |
|---|---|---|---|
| Hybrid vector search (BM25 + bge-small, RRF) | 28.9 | 39.4 | 49.5 |
| **HeadsUp (hybrid + SelfGraph code graph)** | **31.6** | **48.1** | **57.7** |
| Oracle ceiling | 59.1 | 84.7 | 100 |

Precision@5 +8.7 points (95% CI +5.0 to +12.3) and nDCG@10 +8.2 (+3.9 to +12.2), both significant.
Recall@5, the preregistered primary: +2.7 (CI -0.8 to +6.1), not significant. Rerun on HydraDB: precision@5
and recall@5 match SQLite to the reported precision, nDCG@10 0.582 vs 0.581 (8 of 205 per-query records differ). Details: `eval/RESULTS.md`.

### Layer 2: does a briefing stop a coding agent from breaking the merge? (STALE, 12 tasks, 36 agent runs)
| Condition | Passed after merge | Silent break | Merge conflict |
|---|---|---|---|
| No briefing | 0 of 12 | 12 | 0 |
| Vector briefing | 10 of 12 | 1 | 1 |
| HeadsUp briefing | 9 of 12 | 1 | 2 |

Blind agents broke every merge; any briefing fixed most. The pilot cannot separate HeadsUp from vector
(interference 3 vs 2 of 12): these task texts name the helper outright, so text search finds the change too.
Pilot, n = 12, one run each, no significance claim.

## Run it
```
python -m venv .venv
.venv\Scripts\pip install -e vendor/selfgraph[code,mcp] rank_bm25 fastembed numpy tiktoken pyarrow
make data index                 # pinned Django + benchmark data, then index the code graph
make eval                       # every number above, from saved runs; no LLM needed
make eval-fresh                 # rerun the LLM layers from scratch (Codex CLI, gpt-6.1-sol)
python -m headsup.cli brief "your task" --since 2026-12-01
python -m headsup.web           # Change Radar UI on http://127.0.0.1:8765 (#task=... deep links)
```
HydraDB: `docs/hydradb.md` (Docker, one command), then `--store hydradb`.

## Limits, stated plainly
- Django has no CODEOWNERS, so Django teams are simulated from the app a PR touches. The live SelfGraph
  run uses real authors.
- Layer 1 grades file overlap, not breakage. Layer 2 is a 12-task pilot.
- The LLM layers use one model (gpt-6.1-sol, low reasoning effort) through a ChatGPT subscription, so we
  report tokens and seconds per question, not dollars.
