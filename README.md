# HeadsUp

**Know what other teams changed before you change it.**

HeadsUp does two jobs from one SelfGraph code graph in HydraDB. **It gives coding agents the right code from other
files** (the proven part: +9.5 points over the official vector RAG on CrossCodeEval, below), and **it briefs you
before a task** on other teams' recent and open changes that reach the code you will touch.

Before you or your coding agent start a task, HeadsUp tells you which recent or still-open changes by other
teams reach the code the task will touch, directly or through the call graph. Every item names the change,
its owner, its date, and why it is there: a graph path when one exists, otherwise the shared file or
text match, labelled as such. It runs on a
[SelfGraph](https://github.com/hydra-db/selfgraph) code graph stored in [HydraDB](https://github.com/hydra-db/hydradb).
With the graph loaded, briefings took under 2 s in our saved examples. They use no model calls.

**Headline result:** on the official CrossCodeEval test set (400 Python tasks), context chosen by the
SelfGraph code graph and vector search raises exact-match code completion from **39.5% with the benchmark's own vector RAG to
49.0%**, same LLM, matched context budget (+9.5 points, 95% CI +5.8 to +13.3, 50 wins / 12 losses).
[Details](#layer-6-headline-crosscodeeval-official-test-set-same-llm-graph-rag-beats-the-official-vector-rag).

```
$ python -m headsup.cli brief "Add a text_preview(html, n) helper in django/utils/html.py, reusing strip_tags." --since 2025-09-01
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

## Live PR scan

We scanned 47 open PRs on SelfGraph (166 overlapping pairs) with `python scripts/live_repo.py hydra-db/selfgraph`.
HeadsUp found 22 pairs of open PRs linked only by a call, construct or inherit edge with no shared source file. A manual review of both diffs for all 22 found 0 real risks, 2 worth a look and 20 harmless ([review](docs/live/hidden-pairs-review.md)), so these are leads, not warnings to act on blindly.
For example, PR #1362 changed `check_settings`, which calls `as_input` in PR #1439.
The 85 s included fetching PRs, indexing, ingesting changes and comparing pairs.
An earlier version of the scanner missed some edits to different functions in the same file; the saved scan and
the counts above come from the corrected scanner.
The [saved scan](docs/live/hydra-db-selfgraph.md) gives leads for review. We did not test the merges.

## Works on any git repo

`scripts/own_repo.py` turns each non-merge commit since `--since` and each unmerged local branch into a `Change` entity when it touches indexed code. On the author's [take-two repo](docs/own/take-two.md), it indexed 69 files in 8.4 s. Each briefing took under 0.6 s and showed which commits last changed the relevant code. This single-author repo illustrates what changed while I was away. It does not test cross-team coordination.

## Speed

With the graph loaded, a briefing went from a median 526 ms to **13.2 ms (39.9x)**. A fresh process (the CLI, or the
Claude Code hook, which starts one per prompt) went from 10.8 s to **1.4 s (7.6x)** (one CLI task, empty snapshot cache vs a saved one, median of five warm launches). All 205 benchmark briefings stay
identical in both cases. Found by profiling: one in-memory path search instead of about 55 `find_path` queries per
briefing; an `INDEXED BY` hint for a SQLite read that scanned 139,749 rows to find 16; an exact rewrite of SelfGraph's
seed scan, checked score for score against the original; and a snapshot of the prepared indexes, reused until the graph
changes. [How each was found and checked](docs/speed.md).

## How it uses SelfGraph and HydraDB
| HeadsUp needs | SelfGraph / HydraDB feature |
|---|---|
| A graph of the codebase | `code.index()` (incremental, per commit): Django, 869 files, 30,000+ entities, CALLS/CONSTRUCTS/EXTENDS/IMPORTS edges |
| Changes as first-class, citable facts | `insert.text(facts=..., event_time=..., replace_source=True)`: every PR is a `Change` entity with `TOUCHES` edges to the functions it edits, `OWNED_BY` its team, its text kept as the source |
| "What changed since I was away" | the event time on each `TOUCHES` relation (`--since`, MCP `since=`) |
| Map a ticket to real code | name index from `entities.iterate`, plus `search(kinds=["entity"])` |
| What a change can reach | `neighbors(depth, direction, types=[CALLS, CONSTRUCTS, EXTENDS])`, `code.impact()` |
| Explain every item | `find_path()` over call edges, shown in the briefing |
| One codebase, laptop or org server | `HydraDBStore` (Docker `hydradb:0.5.0`) for the shared graph, `SQLiteStore` on a laptop |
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
token count, task by task** (equal on 100 tasks; smaller on the rest by a median of 5 tokens, at most 77).

| Context | Exact match | Edit similarity | Identifier match | Median input tokens | Median seconds |
|---|---|---|---|---|---|
| none (in-file only) | 0.268 | 74.9 | 0.312 | 21,350.5 | 6.4 |
| official vector RAG | 0.395 | 80.7 | 0.438 | 22,041.5 | 6.3 |
| graph only | 0.4275 | 82.0 | 0.470 | 21,800.5 | 6.2 |
| **HeadsUp (graph + vector)** | **0.490** | **84.4** | **0.535** | 22,044.5 | 5.9 |

- **HeadsUp vs official vector: +9.5 exact-match points (95% CI +5.8 to +13.3), 50 wins and 12 losses,
  McNemar p < 0.0001**. Edit similarity rose 3.6 points (CI +2.1 to +5.2).
  The context budget was matched. Actual input counts varied.
- HeadsUp uses up to half the budget for declarations and fills the rest with top vector chunks.
  The +9.5 points compare this combination with vector alone. Adding vector chunks to graph-only
  context gained 6.25 points (CI +2.5 to +10.0). Graph alone gained 3.3 points over vector
  (CI -1.0 to +7.5), an inconclusive result.
- The evidence supports declaration-aware retrieval through the code graph's entity index. It records which file defines a name, lists class members and resolves imports. Following `EXTENDS` changed 27 of 400 contexts. On those tasks, traversal had 2 wins and 0 losses. Overall, the ablation was a statistical tie (9 wins, 10 losses).
- We used our reimplementation of the CrossCodeEval metrics. The local comment check uses Python's tokenizer.
  In a separate check with the upstream comment-removal regex, HeadsUp matched 200/400 lines and vector matched 162/400. The gain stayed at +9.5 points.
  On 272 tasks from repositories outside the development set, the primary gain was 8.1 points (CI +3.7 to +12.5).
- The UI shows all 62 correctness disagreements. We chose task 2236 for the overview.
- Graph-context construction on SQLite took 4 ms at the median and 13 ms at p95. This excludes loading declarations and vector retrieval.
- Design was fixed on 100 separate dev tasks with a retrieval proxy and committed before any test task was
  built or any LLM call was made (`eval/PREREG_CCEVAL.md`, change log). The current file is never indexed.
- The scored run used SQLite. On a seeded subset of 50 test tasks from 47 repositories, HydraDB produced byte-identical `graph_only` and `headsup` contexts on all 50. See the [parity results](eval/results/layer6_hydradb_parity.json).
  On the 50 parity tasks, HydraDB retrieval took 18.5 ms at the median and 131 ms at p95. On this laptop, indexing a repository snapshot took a median of about 1 s on SQLite and about 59 s on HydraDB.
- Rerun: `python eval/run_cceval.py report` (from saved runs) or `make eval`.

### Layers 4 and 5 (controls): bug localization, where the graph does not help
Same model per comparison, 8,000-token contexts, function recall@5. In Layers 4 and 5 the graph ties vector at locating bugs. SWE-bench Lite Django, all 114 issues: function recall@5 92.2% for HeadsUp vs 94.1% for vector (-2.0 points, 95% CI -5.9 to +2.0); the same run with gpt-6.3-astra ties at 96.6% each. SelfGraph's own issues, all 425: 66.3% vs 67.1% (-0.7, CI -2.8 to +1.4). The issue text alone finds the right Django file 93.9% of the time, so that task leaves little room for any retrieval; on SelfGraph, where the issue alone reaches 38.0% function recall@5 (73.6% right file first; 406 of 425 issues have a function to score, Django 102 of 114), retrieval matters, and graph and vector help equally.

### Layer 1: which other PRs touch the same code? (STALE, 205 Django PRs, no LLM)
The table shows the original SQLite run.

| Method | Recall@5 | Precision@5 | nDCG@10 |
|---|---|---|---|
| Hybrid vector search (BM25 + bge-small, RRF) | 28.9 | 39.4 | 49.5 |
| **HeadsUp (hybrid + SelfGraph code graph)** | **31.62** | **48.1** | **57.7** |
| Oracle ceiling | 59.1 | 84.7 | 100 |

Precision@5 +8.7 points (95% CI +5.0 to +12.3) and nDCG@10 +8.2 (+3.9 to +12.2), both significant.
Recall@5 was the primary measure. Its gain of 2.7 points was inconclusive (CI -0.8 to +6.1).
Disabling traversal raised recall@5 slightly from 31.62% to 32.31% in the original SQLite run.
The [corrected run](eval/RESULTS.md) had 30.82% recall@5 on both SQLite and HydraDB.

**Replicated on a second codebase.** The same protocol, unchanged and committed before any data was fetched, on 250 merged
[pytest](https://github.com/pytest-dev/pytest) PRs from 91 authors: precision@5 +5.5 points (95% CI +2.7 to +8.5) and
nDCG@10 +5.5 (+2.8 to +8.3) over hybrid vector search, both significant; recall@5 +0.9, not significant; MRR -4.3, not
significant. The effect is smaller than on Django and the walk again adds nothing. [Full results](eval/RESULTS_L1_PYTEST.md).

**Then tested on held-out repositories.** A second ranking, v2, fuses BM25, dense embeddings and the
code graph side by side instead of nesting the first two. It was picked from three candidates on Django and pytest
only, by a rule committed before any candidate was scored ([protocol](eval/PREREG_L1_MULTI.md)), then scored once
on black and pydantic, 250 merged PRs each, against hybrid vector search on the same PRs:

| Held-out repository | Recall@5 (primary) | Precision@5 | nDCG@10 | MRR |
|---|---|---|---|---|
| black | **+1.7** (+0.9 to +2.6) | **+3.6** (+0.8 to +6.4) | **+6.1** (+4.2 to +7.9) | +1.5 (-2.5 to +5.5) |
| pydantic | **+4.0** (+2.4 to +5.6) | **+13.4** (+10.5 to +16.4) | **+11.6** (+9.0 to +14.1) | **+8.4** (+4.5 to +12.3) |

Points over hybrid, 95% bootstrap CI; bold is significant. v2 wins the preregistered primary metric on both (v1 won it on pydantic only).
pydantic is a clean hold-out; black's v1 numbers were seen before the v2 rule was written, so black tests the frozen v2 with prior knowledge of v1.
The runner scores all three v2 candidates everywhere; only v2_flat was selected and only it is reported.
**Sentry**, a company's production monorepo (184 qualifying PRs from 51 authors; 5,080 files, 5,029 of them Python, indexed in 75
minutes), is the third held-out repository: v2 points the same way (recall@5 +0.6, precision@5 +2.2, nDCG@10 +2.6,
MRR +2.4 over hybrid) but none of it is clearly significant (precision@5 CI +0.0 to +4.3). v1 stays the result of
record for Django. Pairwise tables: [v1 vs hybrid](eval/results/layer1_all_repos.json),
[v2 vs hybrid](eval/results/layer1_all_repos_v2_flat_vs_hybrid.json).

**Where the gain comes from.** A follow-up ablation, declared before it ran, turned the call-graph walk off inside v2
(code-graph seeds only) on all five repositories ([results](eval/results/layer1_v2_walk_ablation.json)):

| Walk on minus walk off | Recall@5 | Precision@5 | nDCG@10 |
|---|---|---|---|
| Django | -1.5 (-3.5 to +0.3) | -0.9 (-2.3 to +0.6) | -0.4 (-1.4 to +0.6) |
| pytest | -0.6 (-1.3 to -0.1) | -0.6 (-1.4 to +0.2) | -0.8 (-1.4 to -0.2) |
| black | +0.1 (-0.2 to +0.4) | -0.6 (-1.3 to +0.2) | -0.8 (-1.2 to -0.3) |
| pydantic | -0.2 (-0.5 to +0.2) | -0.3 (-1.4 to +0.7) | -0.3 (-0.9 to +0.2) |
| **Sentry** | **+2.4 (+0.8 to +4.3)** | **+2.7 (+0.7 to +5.1)** | **+1.9 (+0.3 to +3.7)** |

On the four libraries the gain comes from SelfGraph's code entities, which map task text onto the real functions,
classes and files; following call edges adds nothing or slightly hurts (CrossCodeEval agrees: edge step off 49.25% vs
49.0%). On Sentry, the largest codebase, following call edges helps on three metrics. One repository is not a rule,
but it is the case the walk was built for: many teams, many indirect callers.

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
make setup                      # includes rapidfuzz for edit similarity
make eval                       # replay saved runs without model calls
make index                      # prepare Django for briefings
# Activate .venv before running the Python commands below.
python -m headsup.cli brief "your task" --since 2026-12-01 --store sqlite
python -m headsup.web           # Change Radar UI on http://127.0.0.1:8765 (#task=... deep links)
```
For a fresh Layer 6 run, `make eval-fresh-l6` makes 2,000 calls across five arms including the ablation, before retries. See [reproduction steps](docs/reproduce.md).

HydraDB: `docs/hydradb.md` (Docker, one command), then `--store hydradb`.

## Limits, stated plainly
- Django has no CODEOWNERS, so Django teams are simulated from the app a PR touches. The live SelfGraph
  run uses real authors.
- Layer 1 grades file overlap, not breakage. Layer 2 is a 12-task pilot.
- The LLM layers use gpt-6.1-sol (low reasoning effort), with one Layer 4 replication on gpt-6.3-astra, through a ChatGPT subscription, so we
  report tokens and seconds per question, not dollars.
- The PR briefing (`headsup brief`, MCP `preflight`) ranks by graph tier and score by default. The ranking that
  wins the held-out repos, v2, is `headsup brief --ranking v2` ([headsup/rank.py](headsup/rank.py)); it reproduces
  the evaluated v2 metrics on all 205 Django queries ([check](eval/results/rank_v2_check.json),
  `python scripts/check_rank_v2.py`) when given full PR documents. In the CLI, changes read back from the graph
  carry titles but no bodies or patches and the task also seeds prose names, so CLI rankings are close to, not
  proven equal to, the evaluated ones. It is opt-in because its first call embeds the change pool (2.2 s cold). The agent-context tool (`cross_file_context`) does run the Layer 6 configuration, with a local
  embedding model in place of the benchmark's.
- `cross_file_context` indexes the whole repo, including the file being edited (its own declarations are filtered
  from the output; the benchmark removed the file before indexing). Its graph and vector caches are keyed by repo
  path and rebuilt only on request, so a long-running server can serve a stale index.
