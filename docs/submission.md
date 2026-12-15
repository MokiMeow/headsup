# HeadsUp | Prove It: the HydraDB Hackathon

**HeadsUp raised exact match from 39.5% with official vector RAG to 49.0% on CrossCodeEval.** Layer 6 used a seeded sample of 400 tasks from the official Python test set across 211 repositories. We kept the model (`gpt-6.1-sol`), prompt and per-task token budget fixed.

## Layer 6 | Completing a line of code

CrossCodeEval asks a coding agent to finish a line that depends on code in other files. We changed which parts of those files the agent could read.

| Context | Exact match |
|---|---:|
| None (current file only) | 0.268 |
| Official vector RAG | 0.395 |
| Graph only | 0.4275 |
| **HeadsUp (graph + vector)** | **0.490** |

HeadsUp gained **9.5 percentage points** over vector (95% CI +5.8 to +13.3). It won 50 tasks and lost 12 on exact match (McNemar p < 0.0001). Edit similarity rose 3.6 points (95% CI +2.1 to +5.2). Graph alone gained 3.3 points over vector. That difference was not statistically significant.

We used the benchmark's vector context as released. HeadsUp spends up to half that token budget on definitions from the graph. The highest-ranked vector snippets fill the rest in their original order. HeadsUp caps its context at the vector context's token count for each task. Median input counts were 22,044.5 tokens for HeadsUp and 22,041.5 for vector.

The evidence supports declaration-aware retrieval through the code graph's entity index. It records which file defines a name, lists class members and resolves imports. Following `EXTENDS` changed 27 of 400 contexts. On those tasks, traversal had 2 wins and 0 losses. Overall, the ablation was a statistical tie (9 wins, 10 losses).

We used our reimplementation of the CrossCodeEval metrics. With the upstream comment-removal regex, HeadsUp matched 200/400 lines and vector matched 162/400. The gain stayed at +9.5 points. The UI shows all 62 correctness disagreements. We chose task 2236 for the overview.

We [froze the design](../eval/PREREG_CCEVAL.md#change-log) on 100 separate development tasks before building test contexts or calling the model. SelfGraph never indexes the current file. Graph-context construction on SQLite took 4 ms at the median and 13 ms at p95. This excludes loading declarations and vector retrieval.

The scored run used SQLite. On a seeded subset of 50 test tasks from 47 repositories, HydraDB produced byte-identical `graph_only` and `headsup` contexts on all 50. On the 50 parity tasks, HydraDB retrieval took 18.5 ms at the median and 131 ms at p95. On this laptop, indexing a repository snapshot took a median of about 1 s on SQLite and about 59 s on HydraDB.

## One dependency graph, two jobs

HeadsUp asks which code a change depends on across files. SelfGraph indexes the code. [HydraDB](hydradb.md) stores the graph alongside dated pull requests (PRs).

For a coding agent, HeadsUp reads the code before the cursor. It follows imports and inheritance to find the methods an object can call. For a developer starting a ticket, it follows those connections to changes by other teams. Each PR links to the functions it edits through `TOUCHES` and to its team through `OWNED_BY`.

Paste a ticket into Change Radar or call [`preflight` over MCP](../headsup/mcp_server.py). The briefing names the owner of each open or recent change and shows the call path when available. It labels file and text matches separately. With the graph loaded, briefings took under 2 s in our saved examples. They use no model calls.

## What the briefing finds

In a [live scan of SelfGraph](live/hydra-db-selfgraph.md), PR #1362 changed `check_settings`. It calls `as_input`, which PR #1439 changed in a different file. The scan found 22 pairs of open PRs linked only by a call, construct or inherit edge with no shared source file. A manual review of both diffs for all 22 found 0 real risks, 2 worth a look and 20 harmless ([review](live/hidden-pairs-review.md)), so these are leads, not warnings to act on blindly. The 85 s included fetching PRs, indexing, ingesting changes and comparing pairs. These are leads for review. We didn't test those merges.

**Layer 1.** In the original SQLite run on 205 STALE Django PRs, adding the graph to hybrid search raised precision@5 by 8.7 points. The primary measure, recall@5, rose 2.7 points (95% CI -0.8 to +6.1). That result was inconclusive. The original SQLite run had 31.62% recall@5. The corrected run had 30.82% on both SQLite and HydraDB. We scored shared files and simulated teams from Django app paths.

**Layer 2.** In the STALE merge pilot, 0 of 12 constructed tasks passed after merge without a briefing. Vector passed 10 and HeadsUp passed 9. The tickets named the helpers. The pilot can't distinguish the methods.

## Where the graph didn't help

In Layers 4 and 5 the graph ties vector at locating bugs. SWE-bench Lite Django, all 114 issues: function recall@5 92.2% for HeadsUp vs 94.1% for vector (-2.0 points, 95% CI -5.9 to +2.0); the same run with gpt-6.3-astra ties at 96.6% each. SelfGraph's own issues, all 425: 66.3% vs 67.1% (-0.7, CI -2.8 to +1.4). The issue text alone finds the right Django file 93.9% of the time, so that task leaves little room for any retrieval; on SelfGraph, where the issue alone reaches 38.0% function recall@5 (73.6% right file first; 406 of 425 issues have a function to score, Django 102 of 114), retrieval matters, and graph and vector help equally.

## Who would use it

[Platform teams](business.md) rolling out coding agents could use the same dependency graph to brief developers before an edit and supply definitions while the agent writes code. After setup, `python eval/run_cceval.py report` rebuilds the [Layer 6 results](../eval/results/layer6_cceval.json) from saved runs.

## Works on any git repo

`scripts/own_repo.py` turns each non-merge commit since `--since` and each unmerged local branch into a `Change` entity when it touches indexed code. On the author's [take-two repo](own/take-two.md), it indexed 69 files in 8.4 s. Each briefing took under 0.6 s and showed which commits last changed the relevant code. This single-author repo illustrates what changed while I was away. It does not test cross-team coordination.

## Links

- Video: https://youtu.be/5AU-7Cq3kxM
- Live demo: https://headsup-graph.vercel.app
- Article: https://headsup-graph.vercel.app/article (also on DEV: https://dev.to/mohith/a-code-graph-got-my-ai-agent-95-points-more-cross-file-code-right-it-started-with-12-broken-5314)
- X thread: https://x.com/smohiths/status/2132703090390565000
- SelfGraph PRs: https://github.com/hydra-db/selfgraph/pull/1637 and https://github.com/hydra-db/selfgraph/pull/1638 (both merged)
