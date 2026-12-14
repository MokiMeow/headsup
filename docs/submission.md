# HeadsUp | Prove It: the HydraDB Hackathon

**HeadsUp raised exact match from 39.5% with official vector RAG to 49.0% on CrossCodeEval.** Layer 6 used a seeded sample of 400 tasks from the official Python test set across 211 repositories. We kept the model (`gpt-6.1-sol`), prompt and per-task token budget fixed.

## Layer 6 | Completing a line of code

CrossCodeEval asks a coding agent to finish a line that depends on code in other files. We changed which parts of those files the agent could read.

| Context | Exact match |
|---|---:|
| None (current file only) | 0.268 |
| Official vector RAG | 0.395 |
| Graph only | 0.427 |
| **HeadsUp (graph + vector)** | **0.490** |

HeadsUp gained **9.5 percentage points** over vector (95% CI +5.8 to +13.3). It won 50 tasks and lost 12 on exact match (McNemar p < 0.0001). Edit similarity rose 3.6 points (95% CI +2.1 to +5.2). Graph alone gained 3.3 points over vector. That difference was not statistically significant.

We used the benchmark's vector context as released. HeadsUp spends up to half that token budget on definitions from the graph. The highest-ranked vector snippets fill the rest in their original order. This tests whether definitions help more than lower-ranked snippets.

We [froze the design](../eval/PREREG_CCEVAL.md#change-log) on 100 separate development tasks before building test contexts or calling the model. SelfGraph never indexes the current file. [Graph retrieval](../eval/cceval_ctx.py) takes 4 ms per question at the median (13 ms at p95) after indexing.

The [scored run](../eval/results/layer6_cceval.json) used SQLite. The HydraDB parity check is in progress. Both stores produced byte-identical contexts on every task checked so far ([L6 parity n]).

## One dependency graph, two jobs

HeadsUp asks which code a change depends on across files. SelfGraph indexes the code. [HydraDB](hydradb.md) stores the graph alongside dated pull requests (PRs).

For a coding agent, HeadsUp reads the code before the cursor. It follows imports and inheritance to find the methods an object can call. For a developer starting a ticket, it follows those connections to changes by other teams. Each PR links to the functions it edits through `TOUCHES` and to its team through `OWNED_BY`.

Paste a ticket into Change Radar or call [`preflight` over MCP](../headsup/mcp_server.py). The briefing names the owner of each open or recent change and shows the call path when available. It labels file and text matches separately. With the graph loaded, it takes about 1 to 4 seconds without a model call.

## What the briefing finds

In a [live scan of SelfGraph](live/hydra-db-selfgraph.md), PR #1362 changed `check_settings`. It calls `as_input`, which PR #1439 changed in a different file. Of 31 overlapping pairs, 6 had a direct call and no shared source file. These are leads for review. We didn't test those merges.

**Layer 1.** On 205 STALE Django PRs, adding the graph to hybrid search raised precision@5 by 8.7 points. The primary measure, recall@5, rose 2.7 points (95% CI -0.8 to +6.1). That result was inconclusive. We scored shared files and simulated teams from Django app paths.

**Layer 2.** In the STALE merge pilot, 0 of 12 constructed tasks passed after merge without a briefing. Vector passed 10 and HeadsUp passed 9. The tickets named the helpers. The pilot can't distinguish the methods.

## Where the graph didn't help

In Layers 4 and 5, the graph doesn't beat vector at locating bugs on SWE-bench Lite Django or SelfGraph's own issues. The issue alone identifies the right Django file about 95% of the time. That suggests the model has memorized much of Django. Final runs are in progress. [L4/L5 final]

## Who would use it

[Platform teams](business.md) rolling out coding agents could use the same dependency graph to brief developers before an edit and supply definitions while the agent writes code. After setup, `python eval/run_cceval.py report` rebuilds the [Layer 6 results](../eval/results/layer6_cceval.json) from saved runs.
