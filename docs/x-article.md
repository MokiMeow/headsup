# The pull request I wanted to see before I started coding

At work, I can usually find the code I need. It's harder to find out who else has plans for it.

Say I've been away for a few days. I pick up a ticket to add a text preview. There's already a helper called `strip_tags`. I read it, check its tests and ask my coding agent to reuse it. Somewhere else, a teammate has a pull request open to rename that helper.

I want to hear about that rename while I can still change the plan by editing a sentence in the ticket.

I built HeadsUp for that moment. I give it the same task I'd give my agent. It tells me which pull requests to read first and why.

## The case that made me want a graph

I ran HeadsUp read-only on SelfGraph's own repository. PR #1439 changed validation errors in `as_input`. A different author was editing `check_settings` in PR #1362. The patches had no source file in common.

But `check_settings` calls `as_input`. If I'm editing the caller, I want to check what happens when validation fails.

Vector search can find both changes if their descriptions sound alike. It might even find the function name in a diff. But a similarity score can't tell me which function calls the other. To answer that, I need to look up a relationship in the code.

I used SelfGraph to index the code and HydraDB to store the graph alongside the changes. Each PR gets a `Change` record linked to its author and the functions it edits. Now I can follow a call into another file and find the person working on it. If all I have is a shared file, the briefing says so.

In that [SelfGraph snapshot](live/hydra-db-selfgraph.md), 30 of 32 open PRs edited indexed code. I found 31 overlapping pairs. Of those, 17 involved a direct call. In 6 of those pairs, a file check would have missed the connection entirely. Those 6 pairs covered 4 distinct edges.

I didn't merge those branches. I can't tell you how many would have broken. I can tell you exactly where I'd start reading.

## I turned off the graph walk

I wanted to know whether those extra connections actually helped me pick better PRs. I took 205 Django PRs from STALE-bench. For each one I hid its patch and used the title and description to rank the other 204. A hit meant the patches edited a common source file. I simulated teams from Django app names.

I compared against keyword search combined with dense embeddings. With that baseline, an average of 2.0 of the first 5 suggestions shared a file with the task. Adding the code graph brought that to 2.4. Precision rose by 8.7 points.

I'd picked recall@5 as the primary measure before running the test. It went up 2.7 points, with a 95% confidence interval from -0.8 to +6.1. I couldn't claim a win there.

Then I turned off the walk and kept the code lookup. Recall was slightly better. Under my scoring rule a suggestion like PR #1439 counts as a miss. It edits the other file.

## What broke after the merge

I tried 12 Django tasks with a scripted rename waiting to land. For the text preview, I renamed `strip_tags` to `remove_tags`. Without a warning, the agent wrote `return strip_tags(html)[:n]`. The test passed. After the merge, Python raised a `NameError`. HeadsUp caught that rename. It missed another one, `phone2numeric`, and the briefed agent hit the same error.

Across the [pilot](../eval/RESULTS.md), no unbriefed run passed after merge. With the vector briefing, 10 of 12 passed. With HeadsUp, 9 passed. The tickets named the helpers, so text search had a good shot. I ran each condition once per task.

Django gave me another problem. On early SWE-bench Lite rows, the model found the right file about 95% of the time with the issue alone. That looks like memorization. It leaves little room for retrieval to help at the file level.

So I'm checking the model's top 5 function guesses against the actual fixes. I'm repeating that test on SelfGraph's own issues, using code from before each fix.

- [L4: HeadsUp vs vector function recall@5, 95% CI for difference] [L4 replication: same metrics for gpt-6.3-astra]
- [L5: eligible count, HeadsUp vs vector function recall@5, 95% CI for difference]

## What it costs me

With the graph loaded, a briefing takes about 1 to 4 seconds and makes no model call. Reading the changes takes longer. Median task time in the pilot went from 63 seconds blind to 200 with HeadsUp and 254 with vector search.

I used a subscription for the model tests, so I track usage per question. [L4 cost: median tokens and seconds per question by arm] [L5 cost: median tokens and seconds per question by arm]

For PR #1362, I'd spend that time reading #1439 before deciding how to handle a validation error. That's the decision I built HeadsUp to help me make.
