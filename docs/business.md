# Better context for coding agents at the same token budget

On 400 Python tasks from 211 repositories, HeadsUp raised exact match from 39.5% with CrossCodeEval's official
vector retrieval to 49.0% with the same model. That is **+9.5 percentage points** at the same context budget.
HeadsUp uses part of each task's budget for definitions from other files. The [paired results](../README.md#results)
show 50 wins and 12 losses, with a 95% confidence interval of +5.8 to +13.3 points.

## $2,000 two-week paid pilot on your repository

The first buyer is a platform or developer experience lead at a company with 50 to 500 developers sharing a codebase.
The pilot measures how often better context helps their agent complete code that depends on another file.

**Week one.** Agree on the improvement worth paying for and where the code can be processed. Pick a repository
snapshot and freeze a set of held-out cross-file completions with known answers. Keep the target file out of
the retrieval index. Record the team's current vector baseline and the model settings.

**Week two.** Run a benchmark on that repository using the same method as [`make eval`](reproduce.md).
Give the model the same prompt and token cap for each task, changing only the retrieved context. Score both
answers against the held-out line. Review examples where HeadsUp helped and where it made the answer worse.

The team gets a replayable evaluation with exact-match rates, paired wins and losses, a confidence interval
and [token and latency measurements](cost.md). The fee covers the evaluation even if the baseline wins.
The public benchmark gives a starting point. The buyer's own results determine whether to proceed.

## What teams pay for after the pilot

The [MIT license](../LICENSE) covers the MCP server, agent context and PR scans. Teams can run all of them
themselves for free.

For teams that want us to operate HeadsUp, the proposed **hosted, managed deployment** costs **$10 per developer
per month**. We maintain the deployment, keep the graph current and rerun the evaluation for each repository
after changes. Support includes investigating regressions with the team using saved examples.

To check break-even, compare that fee with the cost of maintaining a self-hosted deployment and running
evaluations in-house. Count time saved on retries only if the team measured it. The [saved runs](cost.md)
record tokens and elapsed time, so they cannot establish dollar savings.

## Collision briefings support code review

A briefing shows which open PRs reach the code a developer is about to edit. On [SelfGraph](live/hydra-db-selfgraph.md),
HeadsUp found 22 pairs with a graph connection and no shared source file. [Reviewers](live/hidden-pairs-review.md)
flagged 2 for a closer look. The call path gives reviewers a place to start checking the diffs.

In the [STALE pilot](../README.md#results), 9 of 12 merges passed with HeadsUp briefings, 10 of 12 with vector
briefings and 0 of 12 without a briefing. Buyers can try a read-only scan during the pilot and judge its usefulness
separately from completion accuracy.
