# HeadsUp

**Know what other teams changed before you change it.**

Before you or your coding agent start a task, HeadsUp tells you which recent or still-open changes by
other teams touch the code the task will touch, directly or through the call graph. Each item comes
with the path that explains it and the person or team to ask. It runs on a
[SelfGraph](https://github.com/hydra-db/selfgraph) code graph stored in [HydraDB](https://github.com/hydra-db/hydradb),
and no LLM is called at query time.

```
HeadsUp pre-flight for: Make QuerySet.bulk_create() return primary keys on SQLite when update_conflicts is used.
1. [recent] db/models team: Fixed #36260 -- Made bulk_create() work with DB-generated primary keys. (PR #19277)
   why it reaches your task: your task names QuerySet.bulk_create, and this change edits it
2. [recent] db/models team: Fixed #36702 -- Fixed bulk_create to correctly return a pk set as an expression. (PR #20041)
   ...
```

## The problem
On a big product, many teams change one codebase at once, and now each of them has AI agents writing
code fast. Nobody reads every other team's PRs. You start your ticket, the agent edits a helper
another team renamed yesterday in a PR you never saw, both PRs pass review on their own, and the merge
breaks. [STALE-bench](https://github.com/illinoisdata/STALE-bench) measured exactly this: coding agents
working blind next to a teammate's change broke the merged code in 97% of cases (105 of 108). Telling
the agent about the other change recovered most of them.

HeadsUp is the "tell the agent" part, done automatically, before the work starts.

## How it uses SelfGraph and HydraDB
| What HeadsUp needs | What it uses |
|---|---|
| A graph of the whole codebase | `graph.code.index()`: 869 Django files, 30,570 entities, 56,855 relations (CALLS, CONSTRUCTS, EXTENDS, IMPORTS, ...) |
| Map a ticket's text to real code | `entities.iterate` name index plus `graph.search(kinds=["entity"])` |
| Find what a change could reach | `graph.neighbors(depth=2, types=[CALLS, CONSTRUCTS, EXTENDS])` |
| Explain why an item is in the briefing | `graph.find_path()` over call edges |
| Same code on a laptop and a server | `SQLiteStore` for tests, `HydraDBStore` (Docker, `hydradb:0.5.0`) for the shared org graph |
| Agents can ask for it | MCP server (`headsup.mcp_server`, tool `preflight`) and a Claude Code `UserPromptSubmit` hook |

## Results
Both protocols were written and committed before any scored run: `eval/PREREG.md`, `eval/PREREG_LAYER2.md`.

### Layer 1: does the code graph find the overlapping PRs better than vector search?
STALE-bench's 205 Django PRs. Given only a PR's title and description, rank the other 204 by whether
they edit the same Django source file.

| Method | Recall@5 | Precision@5 | nDCG@10 |
|---|---|---|---|
| Hybrid vector search (BM25 + bge-small, RRF) | 28.9 | 39.4 | 49.5 |
| **HeadsUp (hybrid + SelfGraph code graph)** | **31.6** | **48.1** | **57.7** |
| Oracle ceiling | 59.1 | 84.7 | 100 |

- Precision@5 +8.7 points (95% CI +5.0 to +12.3) and nDCG@10 +8.2 (+3.9 to +12.2): significant.
- Recall@5, our preregistered primary metric: +2.7 (CI -0.8 to +6.1). **Not significant.** We report it as it is.
- The 2-hop walk adds nothing on this label. The gain comes from grounding the text in real functions
  and files. A file-overlap label cannot reward finding a caller in another file, which is why Layer 2 exists.

Full tables, ablations and a logged bug fix: `eval/RESULTS.md`.

### Layer 2: does a briefing stop a coding agent from breaking the merge?
12 STALE-bench Django tasks. Another team has an open PR that renames the helper the task must reuse.
The same coding agent (Codex, gpt-6.1-sol) does the task under three conditions, then we merge both
changes and run the task's test.

| Condition | Passed after merge | Silent break | Merge conflict |
|---|---|---|---|
| No briefing | 0 of 12 | 12 | 0 |
| Vector briefing | 10 of 12 | 1 | 1 |
| **HeadsUp briefing** | **9 of 12** | 1 | 2 |

- Blind agents broke every merge. Any briefing fixed most of them.
- HeadsUp ties vector here: these task texts name the helper, so text search finds the rename too.
  The pilot proves the briefing matters; Layer 1 is where the graph beats vector search (precision).
- Each silent break with a briefing is the one task where that briefing missed the right change.
- Pilot: n = 12 per condition, one run each, no significance claim. Details: `eval/RESULTS.md`.

## Run it
```
python -m venv .venv && .venv\Scripts\pip install -e vendor/selfgraph[code,mcp] rank_bm25 fastembed numpy asgiref sqlparse
python scripts/index_django.py --store sqlite          # about 2 minutes
python -m headsup.cli brief "your task text" --store sqlite
python -m headsup.web --store sqlite                   # Change Radar UI on http://127.0.0.1:8765
python eval/run_layer1.py --store sqlite               # Layer 1, no LLM, about 3 minutes
```
HydraDB: start the node with Docker (`docs/hydradb.md`), then use `--store hydradb`.
No backend at all: open `ui/index.html` through any static server and it replays recorded briefings.

## Limits, stated plainly
- Teams are simulated (Django has no CODEOWNERS): a PR's team is the Django app it mostly touches.
- The change pool is past PRs from STALE-bench, not live open PRs. A GitHub export plugs in through `--changes`.
- Layer 1 grades file overlap, not breakage. Layer 2 is a 12-task pilot.
- The code graph is from one snapshot (Django, April 2023) to avoid leaking later code into the test.
