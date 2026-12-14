# Who pays for HeadsUp, and why

## The buyer
Platform and developer-experience leads at software companies with 50 to 5,000 engineers, several teams
on one product (a monorepo or a few shared repos), and AI coding agents in daily use (Claude Code, Codex,
Cursor). They own the CI budget, the agent rollout and the incident review, so they feel this pain first.

First users inside that company: the engineer back from leave, the new hire, the on-call engineer, and
every coding agent, which starts each task with no idea what other teams changed this week.

## The pain, with numbers
| Evidence | Source |
|---|---|
| 50% of developers lose 10 or more hours a week; finding information is the top cause, and working across teams is a rising one (3,500 developers surveyed) | [Atlassian, State of DevEx 2025](https://www.atlassian.com/blog/bitbucket/developer-experience-report-2025) |
| 90% of developers use AI, and AI adoption is associated with more delivery instability | [DORA 2025](https://cloud.google.com/blog/products/ai-machine-learning/announcing-the-2025-dora-report) |
| Coding agents unaware of a teammate's concurrent change broke the merged code in 97% of runs; telling them about it recovered most of that | [STALE, arXiv 2609.25396](https://arxiv.org/abs/2609.25396) |
| Our own rerun: 12 of 12 blind merges broke; with a HeadsUp briefing, 9 passed and only 1 broke silently | `eval/RESULTS.md`, Layer 2 |

## Proof it finds real collisions, not only benchmark ones
We ran HeadsUp read-only on **SelfGraph's own repository** (`docs/live/hydra-db-selfgraph.md`):
28 open pull requests; the 26 that edit indexed code come from 14 different authors. HeadsUp found **24 pairs of open
PRs that touch the same code**: 9 edit the same function, 15 edit functions joined by a direct call, and
**5 of those share no file at all**, so a file-overlap tool (Clash, Rosentic, GitHub's own conflict check)
cannot see them. Example: PR #1439 changes `as_input` validation errors; PRs #1362 and #1455 change
`check_settings`, which calls `as_input`. Different files, different authors, one call edge apart.
Every claim in that report names the PR, the author and the exact functions, so a maintainer can check it.

## What exists, and the gap
| Tool type | Examples | What it misses |
|---|---|---|
| Org knowledge graphs | Atlassian Rovo and Teamwork Graph, Unblocked | Answers what exists when you ask; does not warn about what is changing under your task |
| Code search and Q&A | Sourcegraph, Augment | Current code, not who is changing it right now |
| PR review bots | CodeRabbit, Graphite | Run after the code is written |
| Conflict checkers | Clash, Rosentic | File or line overlap of open branches; blind to call edges; late |
| Service catalogs | Backstage, Port | Ownership, not change awareness |

Positioning: *Rovo tells your agent what exists. HeadsUp tells it what changed under it, who is changing it
right now, and the call path that connects it to your task, before it writes a line.*

## Why it has to be a graph (and why SelfGraph and HydraDB)
- The question is relational: task to function, function to caller, caller to someone else's open PR, PR to
  its owner. A vector index ranks similar text; it cannot follow `check_settings` calls `as_input`.
- Time is part of the answer: merged last week vs open now vs superseded. SelfGraph stores every change as a
  versioned Change entity with an event time and a citable source, so "what changed here since I left" is a
  query, not a git archaeology session.
- HydraDB runs it as one shared service for the org; SQLite runs the identical code on a laptop. Both produce
  the same numbers (`eval/RESULTS.md`).
- No LLM at query time: a briefing takes about 1 to 2 seconds and costs nothing per call, so it can run on
  every agent prompt through the Claude Code hook.

## Pricing and the value math
- **Team plan:** $25 per active developer per month, self-hosted on the customer's HydraDB, so code never
  leaves their network. **Enterprise:** org-wide graph, SSO, audit log, per-repo pricing.
- Value, as an assumption to test with design partners: if a briefing saves one developer 30 minutes a week of
  "what changed around this code" (well under the 10 hours the Atlassian survey reports), at a $75/hour
  loaded cost that is about $160 a month per developer, six times the price. One avoided cross-team incident a
  quarter pays for a 50-person team on its own.

## Go to market
1. **Free MCP server and Claude Code hook** (`pip install`, one config block). Developers adopt it bottom-up.
2. **GitHub App** that posts a pre-flight on every new issue and PR, and a CI check that flags open PRs a
   change collides with. This is the team purchase.
3. **Org graph on HydraDB** with ownership from CODEOWNERS, tickets from Jira or Linear, and Slack alerts to
   the owner of the colliding change. This is the enterprise purchase.

Design-partner targets: open-source projects with many concurrent contributors (SelfGraph itself has 28 open
PRs), then mid-size product companies running agents at scale.
