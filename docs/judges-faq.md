# HeadsUp | Judges' questions

### Where did HeadsUp beat vector RAG with the same model?

In Layer 6, HeadsUp raised exact match from **39.5% to 49.0%** on cross-file code completion. We took a seeded sample of 400 tasks from the official CrossCodeEval Python test set across 211 repositories.

| Context | Exact match |
|---|---:|
| None (current file only) | 0.268 |
| Official vector RAG | 0.395 |
| Graph only | 0.4275 |
| **HeadsUp (graph + vector)** | **0.490** |

HeadsUp matched the reference line on 50 tasks that vector missed. Vector matched it on 12 tasks that HeadsUp missed. The gain was 9.5 percentage points (95% CI +5.8 to +13.3, exact McNemar p < 0.0001). Edit similarity improved by 3.6 points (95% CI +2.1 to +5.2). See the [saved results](../eval/results/layer6_cceval.json).

### Is the Layer 6 comparison fair to vector?

We used CrossCodeEval's official vector context exactly as released. Both methods used `gpt-6.1-sol` with the same prompt template and code before the cursor. The vector context's token count set the exact same cross-file budget for HeadsUp on each task. We counted tokens with `o200k_base`. HeadsUp stops when the next line won't fit, so it can use fewer tokens.

HeadsUp spends up to half the budget on graph definitions. It keeps the top half of the vector results by token budget when the graph fills its share. If the graph uses less, more vector text fits. The [context builder](../eval/cceval_ctx.py) always takes snippets in their released order. The comparison measures what graph tokens add in place of lower-ranked vector tokens.

We removed the current file before indexing each task. We chose the split on 100 separate development tasks by checking whether the retrieved code contained names from the reference line. We [froze the design](../eval/PREREG_CCEVAL.md#change-log) before building test contexts or making any model calls.

### Did the graph win on its own?

Graph alone scored 3.3 points above vector (95% CI -1.0 to +7.5). That difference was not statistically significant. Adding vector chunks to graph-only context gained 6.25 points. HeadsUp gained 9.5 points over vector alone.

The evidence supports declaration-aware retrieval through the code graph's entity index. It records which file defines a name, lists class members and resolves imports. Following `EXTENDS` changed 27 of 400 contexts. On those tasks, traversal had 2 wins and 0 losses. Overall, the ablation was a statistical tie (9 wins, 10 losses).

### How did you sample and score the tasks?

We shuffled the official task IDs with seed 42. We took the first 400 tasks whose repositories we could check out at the specified commit. The next 100 usable tasks formed the development set.

We used our reimplementation of the CrossCodeEval metrics. With the upstream comment-removal regex, HeadsUp matched 200/400 lines and vector matched 162/400. The gain stayed at +9.5 points.

The [scorer](../eval/run_cceval.py) trims whitespace at both ends of the first nonempty answer line and compares it with the trimmed reference. Errors count as misses. Every method returned an answer on every task. The confidence intervals use 10,000 paired bootstrap samples. Run `python eval/run_cceval.py report` to score the saved answers again.

### How does line completion relate to a pre-flight briefing?

Both start with the same question. What code does this change depend on across files?

[SelfGraph](../headsup/codegraph.py) indexes the code. [HydraDB](hydradb.md) stores the graph and dated PR facts together. For completion, HeadsUp uses imports and the object at the cursor to find class members and inherited methods. For a briefing, it resolves names in the ticket and follows calls to code other teams changed. The [briefing](../headsup/brief.py) names the owner and shows the path. It labels shared files and text matches separately.

### Did you score Layer 6 on HydraDB?

The scored run used SQLite. On a seeded subset of 50 test tasks from 47 repositories, HydraDB produced byte-identical `graph_only` and `headsup` contexts on all 50.

In the corrected Layer 1 run, [HydraDB](../eval/results/layer1_hydradb_v2fix.json) and [SQLite](../eval/results/layer1_sqlite_v2fix.json) matched on recall@5 and precision@5 to the reported precision. Of 205 query records, 8 differed.

### Are the live SelfGraph overlaps confirmed conflicts?

We didn't test those merges. The [live scan](live/hydra-db-selfgraph.md) found 22 pairs of open PRs linked only by a call, construct or inherit edge with no shared source file. A manual review of both diffs for all 22 found 0 real risks, 2 worth a look and 20 harmless ([review](live/hidden-pairs-review.md)), so these are leads, not warnings to act on blindly. The 85 s included fetching PRs, indexing, ingesting changes and comparing pairs. For example, `check_settings` in PR #1362 calls `as_input` in PR #1439. The authors can review that call together.

The scan maps diffs to the current revision, so older branches can map poorly. It skips tests and docs. The SelfGraph report names real authors. We simulated Django teams from app paths.

### Did HeadsUp find better PRs on STALE?

[Layer 1](../eval/RESULTS.md) used 205 Django PRs. We hid each query patch and ranked the other PRs. In the original SQLite run, adding the graph to BM25 and vector search raised precision@5 by 8.7 points (95% CI +5.0 to +12.3). Recall@5, the primary measure, rose 2.7 points (95% CI -0.8 to +6.1). That gain was inconclusive. The original SQLite run had 31.62% recall@5. The corrected run had 30.82% on both SQLite and HydraDB. Disabling traversal raised original recall@5 to 32.31%. The test rewards shared files. A call across files alone earns no credit.

### Did the briefings prevent broken merges?

In the [Layer 2 STALE pilot](../eval/PREREG_LAYER2.md), 0 of 12 constructed Django tasks passed after merge without a briefing. With vector search, 10 passed. With HeadsUp, 9 passed. The tickets named the helpers, which made the renames easy to search for. We ran each condition once per task. This pilot can't separate the methods or tell us how often real merges break.

### Does the graph help locate bugs?

No: it ties vector on [Layer 4, SWE-bench Lite Django](../eval/PREREG_LAYER4.md) and [Layer 5, SelfGraph's own issues](../eval/PREREG_SGLOC.md). In Layers 4 and 5 the graph ties vector at locating bugs. SWE-bench Lite Django, all 114 issues: function recall@5 92.2% for HeadsUp vs 94.1% for vector (-2.0 points, 95% CI -5.9 to +2.0); the same run with gpt-6.3-astra ties at 96.6% each. SelfGraph's own issues, 377 of 425 scored when this was written: 65.8% vs 66.2% (-0.5, CI -2.7 to +1.8). The issue text alone finds the right Django file 93.9% of the time, so that task leaves little room for any retrieval; on SelfGraph, where the issue alone reaches 38.0% function recall@5 (73.7% right file first; 360 of 377 issues have a function to score, Django 102 of 114), retrieval matters, and graph and vector help equally.

### What does it cost?

Graph-context construction on SQLite took 4 ms at the median and 13 ms at p95. This excludes loading declarations and vector retrieval. On the 50 parity tasks, HydraDB retrieval took 18.5 ms at the median and 131 ms at p95. On this laptop, indexing a repository snapshot took a median of about 1 s on SQLite and about 59 s on HydraDB. Median model time was 5.9 seconds for HeadsUp and 6.3 seconds for vector. Median input counts were 22,044.5 tokens for HeadsUp and 22,041.5 for vector. Those counts cover the whole request. The matched budget applies to cross-file text.

With the graph loaded, briefings took under 2 s in our saved examples. They use no model calls. We used a subscription for the model runs, so we don't have a bill per question.

### Why use a briefing alongside `git log`?

`git log` shows committed history for a path you already know. With HeadsUp you can start from a ticket and a date. It can surface open PRs in the loaded snapshot, even when they edit a caller in another file.

### What can the briefing miss?

HeadsUp only sees changes loaded into the graph. It can miss names it can't resolve and PRs opened since the last update. The [web server](../headsup/web.py) loads the change pool at startup and handles requests serially. We haven't measured performance under organization-wide load.
