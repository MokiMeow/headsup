# Which code should a coding agent read before it finishes a line?

On CrossCodeEval, my coding agent finished 39.5% of lines exactly right with the benchmark's own vector search. With HeadsUp, it got 49.0% right. I kept the same model and the same token budget for each task. I changed what went into that budget.

The part I'd keep from vector search is the top of the list. Further down, I'd trade a similar-looking piece of code for the definition of the object at the cursor.

## What comes after the dot

Imagine the line ends at `self.client.`. Earlier in the file, the code created that client from an imported class. I want to see the methods on that class. If it inherits the method I need, I want the parent class too.

That's a question I already needed HeadsUp to answer for a different reason. What code does this change depend on across files?

I built HeadsUp to warn me when another team changes something my ticket depends on. SelfGraph indexes the code, and HydraDB stores the graph alongside the pull requests. Follow a call to a helper and I can see who's editing it. Stop at the definition and I have something useful to put in a coding agent's prompt.

## How I spent the token budget

For [Layer 6](../eval/PREREG_CCEVAL.md), I took a seeded sample of 400 tasks across 211 repositories from the official CrossCodeEval Python test set. Each task asks the model to finish a line that depends on another file.

I removed the current file before indexing the repository. HeadsUp can read the code before the cursor in the prompt. It uses imports and clues about the object's type to look up definitions in the other files. Graph-context construction on SQLite took 4 ms at the median and 13 ms at p95. This excludes loading declarations and vector retrieval.

I tried different ways to divide the space on 100 separate development tasks. I checked how many names from each reference answer appeared in the retrieved code. I froze the design before building any test context or making any model call.

The official vector baseline uses the context CrossCodeEval released. I capped HeadsUp context at the vector context's token count for each task. Median input counts were 22,044.5 tokens for HeadsUp and 22,041.5 for vector. HeadsUp could spend up to half that budget on definitions. I filled the remaining space with the benchmark's highest-ranked snippets, in order.

I gave `gpt-6.1-sol` the same instructions and the same code before the cursor each time. Here's how often its answer matched the reference line exactly.

| Context | Exact match |
|---|---:|
| Current file only | 0.268 |
| Official vector RAG | 0.395 |
| Graph only | 0.4275 |
| HeadsUp (graph + vector) | 0.490 |

On 50 tasks, HeadsUp got the line right and vector missed it. On 12, the reverse happened. That's a gain of **9.5 percentage points** (95% confidence interval +5.8 to +13.3, McNemar p < 0.0001). Edit similarity rose 3.6 points (95% CI +2.1 to +5.2).

The evidence supports declaration-aware retrieval through the code graph's entity index. It records which file defines a name, lists class members and resolves imports. Following `EXTENDS` changed 27 of 400 contexts. On those tasks, traversal had 2 wins and 0 losses. Overall, the ablation was a statistical tie (9 wins, 10 losses).

Graph alone was 3.3 points above vector. That difference wasn't statistically significant. The [results](../eval/results/layer6_cceval.json) support keeping the best vector matches and giving some of the remaining space to definitions.

The scored run used SQLite. On a seeded subset of 50 test tasks from 47 repositories, HydraDB produced byte-identical `graph_only` and `headsup` contexts on all 50.

## The pull request I'd read first

Back to the other use for that graph. In a [live scan of SelfGraph's open pull requests](live/hydra-db-selfgraph.md), I found different authors editing `check_settings` in PR #1362 and `as_input` in PR #1439. They had no source file in common.

But `check_settings` calls `as_input`. If I'm working on the caller, I'd read the change to validation errors in the other PR before deciding how to handle them.

HeadsUp found 22 pairs of open PRs linked only by a call, construct or inherit edge with no shared source file. A manual review of both diffs for all 22 found 0 real risks, 2 worth a look and 20 harmless ([review](live/hidden-pairs-review.md)), so these are leads, not warnings to act on blindly. The 85 s included fetching PRs, indexing, ingesting changes and comparing pairs. I didn't test those merges.

When I paste a ticket into Change Radar, the pre-flight briefing shows which other teams' changes reach my task. I can see the owner and follow the call path. With the graph loaded, briefings took under 2 s in our saved examples. They use no model calls.

## A warning can help even when text search finds it

In Layer 1, I ranked related PRs for 205 Django changes from STALE. A hit meant the patches shared a file. In the original SQLite run, adding the graph to hybrid search raised precision@5 by 8.7 points. Recall@5, my primary measure, rose 2.7 points. That gain was inconclusive. The original SQLite run had 31.62% recall@5. The corrected run had 30.82% on both SQLite and HydraDB. A cross-file call like the one above would earn no credit.

In the Layer 2 merge pilot, I asked an agent to reuse `strip_tags` while a scripted change renamed it. The preview passed its test alone. After the merge, Python raised a `NameError`.

Across 12 constructed tasks, no unbriefed run passed after merge. With a vector briefing, 10 passed. With HeadsUp, 9 passed. The tickets named the helpers, so text search could find them too. The pilot can't tell us which briefing works better.

## Where I'd skip the graph

In Layers 4 and 5 the graph ties vector at locating bugs. SWE-bench Lite Django, all 114 issues: function recall@5 92.2% for HeadsUp vs 94.1% for vector (-2.0 points, 95% CI -5.9 to +2.0); the same run with gpt-6.3-astra ties at 96.6% each. SelfGraph's own issues, 377 of 425 scored when this was written: 65.8% vs 66.2% (-0.5, CI -2.7 to +1.8). The issue text alone finds the right Django file 93.9% of the time, so that task leaves little room for any retrieval; on SelfGraph, where the issue alone reaches 38.0% function recall@5 (73.7% right file first; 360 of 377 issues have a function to score, Django 102 of 114), retrieval matters, and graph and vector help equally.

I'd use the graph when I have a specific dependency to follow. Before I edit `check_settings`, show me who's changing `as_input`. When I reach that dot in the editor, show my agent the methods it can call.
