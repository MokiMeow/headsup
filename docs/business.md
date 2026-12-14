# HeadsUp go-to-market plan

HeadsUp gives coding agents the definitions they need and warns developers before they edit code another team is changing.

**First buyer.** Target a platform or developer productivity lead at a company with 50 to 500 developers using AI coding agents in a monorepo or tightly coupled services. Start with teams already paying for Copilot, Cursor or Claude Code seats. Look for recent rework where one team changed a shared function while another updated its caller.

## Why now

The [market evidence](market-evidence.md) points to more work arriving at review together.

- Agents started over 40% of pull requests (PRs) in September 2026, according to a GitHub Octoverse search snippet.
- In a study of agent PRs, 40.2% of repositories had agent PRs open together. Of the cross-agent pairs replayed, 41.7% had textual conflicts. That rate gives no lower bound for semantic interference.
- Faros reported 91% longer review time among heavy AI adopters.

## Two jobs per seat

**Give the agent better context.** In [Layer 6](../README.md#results), we capped HeadsUp context at the vector context's token count and used up to half for declarations. On 400 Python tasks from CrossCodeEval, exact match rose from 39.5% to 49.0%. That is **9.5 percentage points**, or about 24% more correct completions at the same token budget with the same model. Graph-context construction on SQLite took 4 ms at the median and 13 ms at p95. This excludes loading declarations and vector retrieval. The [saved results](../eval/results/layer6_cceval.json) report token counts, so we cannot compare dollar charges.

**Warn teams before changes collide.** In a [live SelfGraph scan](live/hydra-db-selfgraph.md), HeadsUp found 22 pairs of open PRs linked only by a call, construct or inherit edge with no shared source file. A manual review of both diffs for all 22 found 0 real risks, 2 worth a look and 20 harmless ([review](live/hidden-pairs-review.md)), so these are leads, not warnings to act on blindly. For example, one PR changed `as_input` and another changed its caller `check_settings`. The scan established neither team boundaries nor breakage.

On constructed [STALE tasks](../README.md#the-problem), [Layer 2](../README.md#results) recorded 0/12 passing merges without a briefing, 9/12 with HeadsUp and 10/12 with a vector briefing. Both helped. STALE found interference in only 1 of 834 runs on mined PR pairs.

## How we reach the buyer

Offer free, self-hosted software for PR scans (licence still to be chosen). Use the SelfGraph example to invite one platform lead to run a read-only scan. Ask the owners of a shared dependency to check the matches together.

The lead configures the [MCP server and Claude Code hook](../README.md#how-it-uses-selfgraph-and-hydradb) centrally. The rollout goal is zero installation for agent users. A planned GitHub App would comment on overlapping PRs so reviewers can see the call path and rate the warning. Offer the paid pilot where both teams recognize a recurring problem.

## Price and break-even

Self-hosted PR detection is free. Test a team plan at **$10 per active developer per month** in pilots. The paid feature is the agent-context MCP tool. Pricing is a hypothesis. At 10 active developers, the plan would cost $100 a month.

**Monthly assumptions for 100 active developers.** Each tries 10 cross-file completions per workday over 20 days. Assume a 5-point accuracy gain on their code and one minute saved per extra correct completion. Separately, assume one avoided cross-team rework event per quarter worth 24 engineer-hours. Exclude any fixes already counted under completions.

| Monthly value at assumed loaded labor rates | $60/hour | $120/hour |
|---|---:|---:|
| Context, 1,000 extra correct completions | $1,000 | $2,000 |
| Warnings, 8 hours of rework avoided | $480 | $960 |
| Total time value | $1,480 | $2,960 |
| Subscription | $1,000 | $1,000 |
| Balance before overhead | +$480 | +$1,960 |
| Break-even minutes per developer per month | 10 | 5 |

Both rates cover the subscription under these assumptions. Free detection could deliver the same warning savings. Counting only MCP context, the monthly balance before overhead is $0 at $60/hour and $1,000 at $120/hour. Deduct alert review time and hosting before buying. Include setup and the pilot fee in the first-year decision.

## Competition

[Rosentic](https://rosentic.com/how-it-works/) checks contracts across branches even when they share no files. Its [free plan](https://rosentic.com/pricing/) includes detection with unlimited scans. Team costs $99 per month. [CodeRabbit](https://www.coderabbit.ai/pricing) uses usage-based pricing for reviews.

The pilot should test whether teams will pay for MCP context when they can already scan for conflicts for free.

## Paid pilot

**Proposed terms and targets.** Charge $2,000 for 4 weeks with two teams on one shared repository. The lead confirms ownership and fixes the test set before setup. Review results weekly.

- **Warnings.** Require at least 5 distinct cross-team pairs flagged before either PR merges and rated useful by reviewers. Record timestamps and the action taken, such as adding a compatibility test. Report dismissed and unrated pairs too.
- **Accuracy.** Require at least a 5-point exact-match gain on held-out cross-file completions from the buyer's repo. Replay each task with vector search alone and with HeadsUp. Match Layer 6's model controls, prompt and token cap. Exclude the current file from the index. Report paired wins and losses.

If both targets pass and documented time savings cover costs, offer seats to the pilot teams. Otherwise deliver the findings and close the pilot without a subscription.

## Risks

- **Atlassian bundling.** Compare against the buyer's existing tools before asking for another seat fee.
- **Alert fatigue.** Deduplicate pairs and mute paths reviewers repeatedly dismiss.
- **Privacy.** Self-host the graph. Keep briefings out of unapproved hosted agents.

## What we have not proven yet

No customer has paid for HeadsUp. The pilot tests whether a lead will pay and whether the gains justify renewing.
