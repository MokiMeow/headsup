# HeadsUp for platform engineering leads

HeadsUp is for the platform engineering lead at an organization with **50 to 500 developers** using
AI coding agents in a shared monorepo or across tightly coupled services. Start with two teams that
recently had to redo work because both changed the same dependency.

One team changes the errors a validator returns. Another team asks an agent to update a caller in a
different file. Both pull requests can merge cleanly. The reviewer needs to know which other change
to read and who owns it while there is still time to agree on the error contract.

HeadsUp uses SelfGraph to connect the task to a function, then follows calls to related changes.
The agent briefing lists related pull requests and their authors when available. Teams can share a graph on
HydraDB. A hosted coding agent sees any briefing text passed to it.

**Why now.** Agents started over 40% of GitHub PRs in September 2026, up from 17% in March, and in 40% of
repositories with agent PRs two agent PRs are open at the same time. Heavy AI adoption doubles merged PRs while
review time rises 91%. Every one of those parallel changes is a chance for one owner's edit to break another's.
Sources and the price band buyers already pay for adjacent tools ($20 to $60 per developer per month):
[`market-evidence.md`](market-evidence.md).

**The same graph makes the buyer's agents better, measurably.** On the official CrossCodeEval test set,
feeding an agent the cross-file definitions HeadsUp's graph resolves raised exact-match code completion from
39.5% (the benchmark's own vector RAG) to 49.0%, same model and token budget
([Layer 6](../README.md)). So the seat a platform lead buys does two jobs: warn before a cross-team collision,
and give every agent in the org better context. That second job is what Unblocked ($29 to $35 per seat) and
Sourcegraph (from $16K a year) already sell.

## What the evidence supports

In the [SelfGraph snapshot](live/hydra-db-selfgraph.md), HeadsUp flagged 31 overlapping pairs
among 32 open pull requests. Six pairs shared no source file. For example, PR #1439 changed
`as_input` while #1362 and #1455 changed its caller, `check_settings`. The snapshot cannot tell
us whether those authors belonged to different teams or found an alert useful.

[STALE](https://arxiv.org/abs/2609.25396) reported breakage in 97% of blind runs on constructed
Django tasks. The corresponding pattern was rare in mined PR pairs (1 in 834). In our
[12-task pilot](../eval/RESULTS.md#layer-2-pilot-results), zero blind merges passed, nine passed
with HeadsUp and ten with a vector briefing. Both briefings left one silent break.

[Atlassian's 2025 developer survey](https://www.atlassian.com/blog/bitbucket/developer-experience-report-2025)
identifies finding information as a major source of lost time.
[DORA 2025](https://cloud.google.com/blog/products/ai-machine-learning/announcing-the-2025-dora-report)
reports an association between AI adoption and delivery instability. Neither study measures time
saved by HeadsUp.

## Paid pilot

**$2,000 fixed for 4 weeks**, covering two teams and up to 50 developers. The offer includes
read-only setup on one shared codebase, weekly reviews of flagged pairs and a final decision report.
The platform lead supplies the team roster and picks the shared dependency. We record each alert
with its timestamp, the two PR links and the code path that connects them.

The **success metric** counts distinct cross-team overlaps that HeadsUp flags before either PR merges
and reviewers rate useful. The proposed pass mark is five in four weeks. Count a pair once, only
when a reviewer names an action the alert prompted, such as adding a compatibility test or agreeing
on merge order. Report every dismissed and unrated pair alongside the count. Neither earns credit.

Each week, reviewers estimate rework avoided and log minutes spent checking all alerts. Divide the
difference by the number of participating developers. If the pilot misses the pass mark or average
weekly time saved falls below break-even, stop before expanding access.

## Break-even

**Pricing assumptions** include the monthly prices below, loaded engineer costs of $60 or $120
per hour, 52 weeks and 12 billed months per year. Each minute saved after review time is valued
at loaded cost. These thresholds cover the subscription alone. Add setup, hosting and the pilot
fee when calculating the full first-year cost.

| Assumed price per developer per month | Minutes saved per developer per week at $60/hour | At $120/hour | Cost of one prevented incident needed to cover a year at 100 seats |
|---:|---:|---:|---:|
| $13 | 3 | 1.5 | $15,600 |
| $26 | 6 | 3 | $31,200 |
| $39 | 9 | 4.5 | $46,800 |

Weekly minutes = monthly price × 12 × 60 ÷ (52 × hourly cost).

**Incident-only assumptions** are 100 paid seats, one prevented incident per year and zero credit
for routine time savings. The last column equals 100 × 12 × monthly price. For example, assume
an incident takes 150 engineer-hours to resolve. Labor would cost $9,000 at $60/hour or $18,000
at $120/hour. Only the latter covers the lowest annual price. Use the buyer's incident records
for this estimate. A useful alert alone cannot establish that an incident was prevented.
