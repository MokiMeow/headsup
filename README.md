# HeadsUp

**Know what other teams changed before you change it.**

Before you or your coding agent start a task, HeadsUp tells you which recent or still-open changes by other
teams reach the code the task will touch, directly or through the call graph. Every item names the change,
its owner, its date, and why it is there: a graph path when one exists, otherwise the shared file or
text match, labelled as such. It runs on a
[SelfGraph](https://github.com/hydra-db/selfgraph) code graph stored in [HydraDB](https://github.com/hydra-db/hydradb).
No LLM is called to build a briefing: once the graph is loaded, a briefing takes about 1 to 4 seconds.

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
`eval/PREREG_SWEBENCH.md`, `eval/PREREG_LAYER4.md`. Statistics are paired bootstrap, 10,000 resamples.

### Layer 4 (headline): same LLM, vector RAG vs graph RAG, SWE-bench Lite
LAYER4_RESULTS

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
