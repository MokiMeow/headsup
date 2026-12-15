# A code graph got my AI agent 9.5 points more cross-file code right. It started with 12 broken merges.

Another team renames `strip_tags()` to `remove_tags()`. On my branch, the agent adds `text_preview()` and calls the old name.

Git merges the branches without a conflict. Django raises `NameError: name 'strip_tags' is not defined`.

I staged that collision in Django using a task from STALE. The detail that bothers me is in the ticket itself. It told the agent to reuse `strip_tags`.

I built HeadsUp on SelfGraph and HydraDB so coding agents can see which definitions they depend on and which open PRs are changing them. I tested those two jobs separately.

## 38 more correct completions at the same token budget

I sampled 400 tasks from CrossCodeEval's official Python test set, across 211 repositories. Each task asks a model to finish a line using code from other files.

I kept the top results from vector search and traded some lower-ranked snippets for declarations from the code graph.

**HeadsUp scored 49.0% exact match against 39.5% for CrossCodeEval's official vector RAG.**

That's **+9.5 percentage points** (95% CI +5.8 to +13.3, McNemar p < 0.0001). HeadsUp got 50 lines right that vector search missed. Vector search got 12 right that HeadsUp missed.

I used the benchmark's vector snippets as released. Both runs used `gpt-6.1-sol` and the same prompt template. Each task's vector context set the token cap for HeadsUp.

**It holds on a second model family.** I wrote the plan down before running it, then reran the same 400 tasks with `gpt-6.3-astra`. HeadsUp scored **51.5% against 42.3%: +9.3 points** (95% CI +5.5 to +13.3), with 52 wins and 15 losses (p = 6.5 × 10⁻⁶). Two models, two gains of the same size.

**It's also cheaper per answer.** HeadsUp's answers used 23% fewer output tokens (median 27 vs 35). The graph-only context was 40% smaller than vector RAG's (383 vs 636 tokens on average) and still scored at least as well (42.8% vs 39.5%).

For scale: published graph methods report +6.7 (CodexGraph) and +6.8 to +8.5 (RANGER) over their own baselines.

## The trap in task 2793

Here's where `client.py` cuts off.

```python
def api_submit_job(self, job: NewJob) -> Job:
    res = self._smart_call(raw_api.post_job, payload=job.to_dict())
    return Job.
```

With vector context, the model wrote `from_dict(res)`. I'd have guessed the same thing. There's a `to_dict()` right above the cursor.

Look at the type hints, though. The object going out is a `NewJob`. The one coming back is a `Job`. They live in different files.

HeadsUp put this line from `sbi_web_api_py/job.py` in front of the model.

```python
def from_json(data: JsonObject) -> 'Job':
```

The model wrote `from_json(res)`, an exact match. The official vector context never mentioned `from_json`. HeadsUp used 629 of the 640 available tokens.

## The part of the graph I could switch off

Vector search ranked snippets by similarity to the code near the cursor. At `Job.`, I want to jump straight to the class.

SelfGraph builds a declaration index from the code. HeadsUp resolves imports against it to find the file that defines `Job` and list the methods on that class.

I spend up to half the cross-file budget on declarations, then fill the remaining space with the top vector snippets in their original order. I exclude the file being completed from the index.

I chose that split on 100 separate development tasks and committed the design before the test run. On the 272 test tasks from repos outside that sample, HeadsUp still gained 8.1 points.

The graph alone scored 42.75%. Its lead over vector search was statistically inconclusive. I'd keep both.

Switching off the walk to parent classes changed only 27 of 400 contexts. Exact match was 49.25% with the walk off and 49.0% with it on. That points to declaration lookup as the main source of the gain.

## Back to the broken merge

Even perfect lookup on my branch would find `strip_tags()`. It still exists there.

I use SelfGraph to turn pull request text into `Change` records linked to the functions each PR edits. HydraDB stores them alongside the code graph. Before work starts, the agent can request a briefing over MCP. I see the same briefing in the CLI, with each PR's owner, date and the path to my code.

With the SQLite graph loaded, a briefing took about **13 ms** at the median across 205 Django tasks. It uses no model tokens.

For `text_preview()`, the first item was the rename. This time the agent tried `remove_tags` first and fell back to `strip_tags`. Its patch passed before and after the merge.

I ran each of the 12 constructed Django tasks once per condition and counted how many passed after the merge.

- Without a briefing, 0 of 12.
- With HeadsUp, 9 of 12.
- With a vector briefing, 10 of 12.

The tickets named the helpers, giving text search a good clue. This pilot convinced me to brief the agent before it edits. It's too small to pick a winner.

## Where following calls helped

I used each PR's title and description to find other PRs that touched the same source files. I measured the fraction of those related PRs that made the top five, or recall@5.

I chose the ranking on Django and pytest. Against keyword plus vector search, it gained 4.0 recall points on pydantic and 1.7 on black, with 250 PRs each. I held both out for this ranking, though I'd seen earlier results on black.

On Sentry, turning on the call-graph walk added a statistically significant **+2.4 recall@5 points** (95% CI +0.8 to +4.3) over the same ranking with the walk off. Sentry was the only repo where the walk clearly helped.

I read both diffs for 22 pairs of open SelfGraph PRs connected through code despite sharing no source file. I marked 20 harmless. Two deserved a closer look.

That's why I'd put the briefing in the agent's prompt. I wouldn't let it block a merge.

## Check my work

I ran CrossCodeEval on SQLite. When I repeated retrieval on HydraDB, the contexts matched byte for byte on **50/50** sampled tasks.

Run `make eval` to replay the saved runs and check the numbers without calling a model.

https://github.com/MokiMeow/headsup

The demo shows all 62 cases where only one answer was right. Start with a loss. In task 1759, both runs picked the right method. With HeadsUp, the model passed `q_weight`. With vector context, it correctly passed `q_weight.t()`.

https://headsup-graph.vercel.app/#context=project_cc_python%2F1759

The 2:40 film walks through it: https://headsup-graph.vercel.app/headsup-film.mp4

## What went back upstream

While building this I found two slow paths in SelfGraph itself: a SQLite label scan, and search seeds scored by looping over every entity. I filed both as issues (#1631 and #1632), a maintainer reproduced them, and **both fixes are now merged** into SelfGraph, in its Python and TypeScript SDKs:

- [selfgraph#1637](https://github.com/hydra-db/selfgraph/pull/1637): label lookups use the `nodes_label` index.
- [selfgraph#1638](https://github.com/hydra-db/selfgraph/pull/1638): search seeds scored through postings, 74 ms to 7.6 ms per search on pydantic's graph, same results.

## Watch it

- **Live walkthrough (3:03):** a brand-new task briefed by the local graph on my laptop, not a replay: [youtu.be/rCnJo9ukVq0](https://youtu.be/rCnJo9ukVq0)
- **Launch film (2:40):** [youtu.be/5AU-7Cq3kxM](https://youtu.be/5AU-7Cq3kxM)
- **Seven diagrams:** [headsup-graph.vercel.app/diagrams](https://headsup-graph.vercel.app/diagrams)
- **Code and `make eval`:** [github.com/MokiMeow/headsup](https://github.com/MokiMeow/headsup)

I built HeadsUp for Prove It, the HydraDB Hackathon. @hydra_db

## Thread

**1/3**

I staged a collision. One team renames a helper. My AI agent calls the old name.

All 12 patches passed alone and merged without conflicts. All 12 failed their post-merge checks.

I built HeadsUp for @hydra_db's Prove It hackathon to brief agents before they edit.

**2/3**

CrossCodeEval task 2793 ends at `return Job.`

With vector search, the model saw job.to_dict() and guessed from_dict(res). HeadsUp found the Job class. The model wrote from_json(res).

400 tasks, same model and token budget. Exact match rose from 39.5% to 49.0%.

**3/3**

HeadsUp beat CrossCodeEval's official vector RAG by 9.5 points (95% CI +5.8 to +13.3, p < 0.0001).

Inspect all 50 wins and 12 losses in the demo. Run make eval to check the saved results.

https://headsup-graph.vercel.app
https://github.com/MokiMeow/headsup
