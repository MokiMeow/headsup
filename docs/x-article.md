# I added a code graph to CrossCodeEval's vector RAG and gained 9.5 points at the same token budget

You come back after three days off. Another team's agent renamed a helper yesterday. Your agent reuses the old name. Both PRs pass review on their own. The merge breaks.

Nobody reads every other team's PRs. And vector search, the tool your agent uses to find code, can't see that link. It finds text that looks like your ticket. It doesn't know which function calls which.

So I built HeadsUp. SelfGraph indexes the codebase and turns PR text into `Change` entities. HydraDB stores it all as one shared graph: functions, classes, imports, call, construct and inherit edges, and who changed what and when. Then I tested it on a public benchmark against a fair baseline.

## The test: CrossCodeEval, official test set

CrossCodeEval (NeurIPS 2023) asks a model to finish a line of code that depends on definitions in other files. It ships its own vector RAG (OpenAI embeddings). I used it exactly as released.

- 400 tasks from the official Python test set, 211 real repositories
- Same LLM (gpt-6.1-sol), same prompt
- My context capped at the vector context's token count, task by task (median 22,044.5 tokens vs 22,041.5)
- Design frozen on 100 separate dev tasks and committed to git before any test run

| Context | Exact match |
|---|---:|
| Current file only | 26.8% |
| Official vector RAG | 39.5% |
| Graph only | 42.8% |
| **HeadsUp (graph + vector)** | **49.0%** |

That is +9.5 points (95% CI +5.8 to +13.3). HeadsUp got 50 lines right that vector missed; vector got 12 that HeadsUp missed. McNemar p < 0.0001. On the 272 tasks from repositories outside my development sample, the gain is +8.1 (CI +3.7 to +12.5).

Median input tokens were nearly identical, and median time per question was 5.9 s for HeadsUp vs 6.3 s for vector. Graph retrieval took 4 ms at the median on SQLite and 18.5 ms on HydraDB, with the graph already indexed. Same input budget, about 24% more exact matches.

## One task, side by side

Task 2793 ends here:

```python
res = self._smart_call(raw_api.post_job, payload=job.to_dict())
return Job.
```

With the vector context, the model wrote `from_dict(res)`. It looks right. It's wrong. With HeadsUp, it wrote `from_json(res)`, the real method on `Job`, defined in another file.

Vector search ranks chunks by how much they look like the code near the cursor. A class definition often looks nothing like the line that uses it. The graph's entity index records which file defines a name, lists class members and resolves imports. So HeadsUp spends up to half the budget on those definitions and fills the rest with the benchmark's own top vector chunks.

Two results kept me honest. Graph alone beat vector by 3.3 points, but that was inconclusive; the mix is what wins. And turning off inheritance edges changed 27 of 400 contexts and scored 49.25%, a tie. The results point to declaration lookup as the main source of the gain.

On bug localization (SWE-bench Lite Django, SelfGraph's own issues), graph and vector tie within noise. The baseline is strong; the graph's value is in connections.

## Back to the broken merge

Before a task starts, HeadsUp lists recent and open changes by other teams that reach the code you'll touch, with owner, date and, where one exists, the call path. No LLM: 13.2 ms median per briefing with the graph loaded.

- **Ranking.** On 205 Django PRs from STALE, adding the graph to hybrid BM25 + dense search raised precision@5 by 8.7 points and nDCG@10 by 8.2. My primary measure, recall@5, rose 2.7, which was inconclusive. A second ranking, chosen by a preregistered rule, won on pydantic, a clean hold-out: recall@5 +4.0, precision@5 +13.4.
- **Merges.** In a pilot of 12 constructed rename tasks graded by Django tests, agents with no briefing broke all 12 merges. With a HeadsUp briefing, 9 of 12 passed. A vector briefing passed 10; those tickets named the helper, so text search found it too. The pilot shows briefings matter. It can't rank the two.
- **Hidden links.** On 47 open PRs in SelfGraph itself, HeadsUp found 22 pairs linked only by a call, construct or inherit edge, with no shared source file. My hand review of both diffs: 2 worth a closer look, 20 harmless. Leads, not alarms.

## Two patches back to SelfGraph

Profiling my runs turned up two slow paths in SelfGraph's search. My patches, with tests, take it from 74.0 ms to 7.6 ms median (9.7x) with identical results on 120 queries. Filed as selfgraph#1631 and #1632, per the project's issue-first process.

## Check it yourself

The headline run used SQLite. On 50 seeded test tasks, HydraDB returned byte-identical contexts on all 50. `make eval` replays the saved runs, rechecks the published results and fails on any difference; `make eval-fresh-l6` reruns the 2,000 model calls.

- Live demo: https://headsup-graph.vercel.app. The Agent context page shows all 62 tasks where the two arms disagreed.
- Repo: https://github.com/MokiMeow/headsup (MIT)

Agents get HeadsUp through an MCP server. People get the CLI, a web UI and a Claude Code hook that briefs before a task.

If your team ships with agents into one codebase, tell me where it breaks for you.

Built for Prove It: the HydraDB Hackathon. @hydra_db

## Thread

**1/3**
400 official CrossCodeEval tasks. Same model, same token budget.

The benchmark's own vector RAG: 39.5% exact match.
SelfGraph code graph + vector: 49.0%.

+9.5 points, 95% CI +5.8 to +13.3, p < 0.0001.

I built HeadsUp for @hydra_db's Prove It hackathon.

**2/3**
One task ended at `return Job.`

Vector context: the model wrote `from_dict(res)`. Wrong.
HeadsUp found the class definition in another file: `from_json(res)`. Right.

Same graph briefs you on other teams' changes before you start. 13.2 ms, no LLM.

**3/3**
`make eval` rechecks the published results from saved runs.

Also two SelfGraph patches: search 74.0 ms to 7.6 ms (selfgraph#1631, #1632).

Demo: https://headsup-graph.vercel.app
Code: https://github.com/MokiMeow/headsup
