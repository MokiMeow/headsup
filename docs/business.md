# Who pays for HeadsUp, and why

## Buyer
Engineering orgs with 50 or more developers across several teams on a shared codebase or monorepo,
now using AI coding agents (Claude Code, Codex, Cursor). Platform or developer-experience teams own
the budget.

## The cost today
- Merge breakage between teams is found late: in CI, in review, or in production. Each one costs a
  revert, a context switch for two teams, and often an incident.
- Agents make it worse. They write code fast from the checkout in front of them and never read
  another team's open PRs. STALE-bench measured 97% breakage for agents working blind next to a
  teammate's change, and most of it is fixed by telling the agent.
- Developers returning from leave, new hires and on-call engineers rebuild "what changed around
  this code" by hand from git log, Slack and PR lists.

## What exists, and the gap
| Tool type | Examples | What it misses |
|---|---|---|
| Doc and code Q&A | Unblocked, Sourcegraph Cody, Atlassian Rovo | Answers questions after you ask; does not warn before you start |
| PR review bots | CodeRabbit, Graphite reviewer | Run after the code is written |
| Conflict checkers | Clash, Rosentic | File-level overlap of open branches, no call graph, late |
| Service catalogs | Backstage, Port | Ownership, not change awareness |

HeadsUp runs **before** the work, at the **function and call-graph** level, across **merged and open**
changes, and it hands the result straight to the agent through MCP or a hook.

## Why SelfGraph and HydraDB
- One graph for code, changes and owners, with history: what changed when is a first-class question.
- HydraDB runs as a shared service for the whole org; SQLite runs the same code on a laptop.
- No LLM at query time: briefings take about 1.5 seconds and cost nothing per call.

## Pricing sketch
Per active developer per month, priced under a single avoided incident per team per quarter.
Self-hosted on the customer's own HydraDB, so code never leaves their network.
