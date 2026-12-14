# Which code should a coding agent read before it finishes a line?

On CrossCodeEval, my coding agent finished 39.5% of lines exactly right with the benchmark's own vector search. With HeadsUp, it got 49.0% right. I kept the same model and the same token budget for each task. I changed what went into that budget.

The part I'd keep from vector search is the top of the list. Further down, I'd trade a similar-looking piece of code for the definition of the object at the cursor.

## What comes after the dot

Imagine the line ends at `self.client.`. Earlier in the file, the code created that client from an imported class. I want to see the methods on that class. If it inherits the method I need, I want the parent class too.

That's a question I already needed HeadsUp to answer for a different reason. What code does this change depend on across files?

I built HeadsUp to warn me when another team changes something my ticket depends on. SelfGraph indexes the code, and HydraDB stores the graph alongside the pull requests. Follow a call to a helper and I can see who's editing it. Stop at the definition and I have something useful to put in a coding agent's prompt.

## How I spent the token budget

For [Layer 6](../eval/PREREG_CCEVAL.md), I took a seeded sample of 400 tasks across 211 repositories from the official CrossCodeEval Python test set. Each task asks the model to finish a line that depends on another file.

I removed the current file before indexing the repository. HeadsUp can read the code before the cursor in the prompt. It uses imports and clues about the object's type to look up definitions in the other files. Once the index is ready, that lookup takes 4 ms per question at the median.

I tried different ways to divide the space on 100 separate development tasks. I checked how many names from each reference answer appeared in the retrieved code. I froze the design before building any test context or making any model call.

The official vector baseline uses the context CrossCodeEval released. I counted its tokens for each task. HeadsUp could spend up to half that budget on definitions. I filled the remaining space with the benchmark's highest-ranked snippets, in order.

I gave `gpt-6.1-sol` the same instructions and the same code before the cursor each time. Here's how often its answer matched the reference line exactly.

| Context | Exact match |
|---|---:|
| Current file only | 0.268 |
| Official vector RAG | 0.395 |
| Graph only | 0.427 |
| HeadsUp (graph + vector) | 0.490 |

On 50 tasks, HeadsUp got the line right and vector missed it. On 12, the reverse happened. That's a gain of **9.5 percentage points** (95% confidence interval +5.8 to +13.3, McNemar p < 0.0001). Edit similarity rose 3.6 points (95% CI +2.1 to +5.2).

Graph alone was 3.3 points above vector. That difference wasn't statistically significant. The [results](../eval/results/layer6_cceval.json) support keeping the best vector matches and giving some of the remaining space to definitions.

I scored the SQLite run. I'm rebuilding the contexts on HydraDB. Every task checked so far produced identical text, byte for byte ([L6 parity n]).

## The pull request I'd read first

Back to the other use for that graph. In a [live scan of SelfGraph's open pull requests](live/hydra-db-selfgraph.md), I found different authors editing `check_settings` in PR #1362 and `as_input` in PR #1439. They had no source file in common.

But `check_settings` calls `as_input`. If I'm working on the caller, I'd read the change to validation errors in the other PR before deciding how to handle them.

HeadsUp found 31 overlapping pairs. In 6 pairs, a direct call linked changes that shared no source file. I didn't test those merges.

When I paste a ticket into Change Radar, the pre-flight briefing shows which other teams' changes reach my task. I can see the owner and follow the call path. It takes about 1 to 4 seconds with the graph loaded, without a model call.

## A warning can help even when text search finds it

In Layer 1, I ranked related PRs for 205 Django changes from STALE. A hit meant the patches shared a file. Adding the graph to hybrid search raised precision@5 by 8.7 points. Recall@5, my primary measure, rose 2.7 points. That gain was inconclusive. A cross-file call like the one above would earn no credit.

In the Layer 2 merge pilot, I asked an agent to reuse `strip_tags` while a scripted change renamed it. The preview passed its test alone. After the merge, Python raised a `NameError`.

Across 12 constructed tasks, no unbriefed run passed after merge. With a vector briefing, 10 passed. With HeadsUp, 9 passed. The tickets named the helpers, so text search could find them too. The pilot can't tell us which briefing works better.

## Where I'd skip the graph

In Layers 4 and 5, the graph doesn't beat vector at locating bugs in SWE-bench Lite Django or SelfGraph's own issues. The issue alone gets the model to the right Django file about 95% of the time. That suggests substantial memorization. Final runs are still in progress. [L4/L5 final]

I'd use the graph when I have a specific dependency to follow. Before I edit `check_settings`, show me who's changing `as_input`. When I reach that dot in the editor, show my agent the methods it can call.
