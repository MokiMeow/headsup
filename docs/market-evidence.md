# Market evidence: is the pain real, and do companies pay for tools like this?

Public sources only, collected 2026-12-14. **(page)** = we read the primary page. **(snippet)** = seen in
search results or secondary coverage only; check before quoting. No customer quotes are invented here: we have
none yet, and the pilot offer in [`business.md`](business.md) is how we would get them.

## 1. Agents are multiplying parallel changes to the same code
| Evidence | Figure | Source |
|---|---|---|
| Agent PRs that run alongside another agent PR in the same repo | 40.2% of repos have co-active agent PR pairs, holding 79.4% of agent PRs; textual conflict rate 41.7% for cross-agent pairs (747 replayed pairs, 33,596 agent PRs, 2,807 repos). Semantic conflicts, the kind HeadsUp targets, are not counted, so this is a floor. | [arXiv 2607.04697, Jul 2026](https://arxiv.org/abs/2607.04697) (page) |
| Share of PRs started by agents | over 40% of September 2026 PRs (about 110M), up from 17% in March | [GitHub Octoverse 2026](https://github.blog/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/) (snippet) |
| What heavy AI adoption does to a team | 98% more PRs merged, review time +91%, PR size +154%, bugs per developer +9%, company-level delivery flat (10,000+ developers, 1,255 teams; vendor data) | [Faros AI, Jul 2025](https://www.faros.ai/blog/ai-productivity-paradox-report-2025) (page) |
| AI and stability | AI adoption raises throughput but still increases delivery instability | [DORA 2025](https://dora.dev/research/2025/dora-report/) (snippet) |

## 2. Developers already lose the time HeadsUp saves
| Evidence | Figure | Source |
|---|---|---|
| Time lost to non-coding friction | 50% of developers lose 10+ hours a week; top causes include finding information about services, docs and APIs, and working across teams; AI time savings are cancelled by this friction (3,500 respondents, 6 countries) | [Atlassian State of DevEx 2025](https://www.atlassian.com/blog/developer/developer-experience-report-2025) (page) |
| Trust in agents | 87% of developers are concerned about the accuracy of AI agents | [Stack Overflow survey 2025](https://stackoverflow.blog/2025/07/29/developers-remain-willing-but-reluctant-to-use-ai-the-2025-developer-survey-results-are-here) (snippet) |
| Clean merges that still break | Git applies both edits when they interfere semantically; build and test breaking conflicts are studied as their own class (208 Java projects) | [Shen et al., TOSEM 2023](https://people.cs.vt.edu/~gulzar/assets/pdf/tosem22_merge.pdf) (snippet) |
| The mechanism, measured | Agents working blind next to a teammate's renaming change broke the merged code in 97% of constructed Django runs; a note about the change fixed most | [STALE](https://arxiv.org/abs/2609.25396), and our Layer 2 rerun: 0 of 12 passed blind, 9 to 10 of 12 with a briefing |

## 3. When one change silently breaks another owner's code, it is expensive
| Incident | What happened | Source |
|---|---|---|
| Cloudflare, 18 Nov 2025 | A database permissions change made a query return duplicate rows, doubling a feature file consumed by another component; the proxy hit its limit and returned 5xx errors for about 5h46m | [Cloudflare postmortem](https://blog.cloudflare.com/18-november-2025-outage/) (page) |
| Google Cloud, 12 Jun 2025 | A policy change hit Service Control code added two weeks earlier without error handling or a flag; the binary crashed globally for about 7.5 hours | [Google Cloud incident report](https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW) (snippet) |
| Cost of an hour down | over 90% of mid-size and large firms put one hour of downtime above $300,000 (self-reported) | [ITIC 2024](https://itic-corp.com/?p=3152) (snippet) |

## 4. Companies already pay per developer for adjacent tools
| Tool | What it does | Public price per developer per month | Traction | Source |
|---|---|---|---|---|
| Graphite | stacked PRs, AI review, merge queue | $20 to $40 | $52M Series B; acquired by Cursor (Dec 2025) | [pricing](https://graphite.com/pricing) (page), [Fortune](https://fortune.com/2025/12/19/cursor-ai-coding-startup-graphite-competition-heats-up/) |
| CodeRabbit | AI PR review | $24 to $90, or $1 per review | ARR above $15M, 8,000+ paying customers, $550M valuation (Sep 2025) | [pricing](https://coderabbit.ai/pricing) (page), [TechCrunch](https://techcrunch.com/2025/09/16/coderabbit-raises-60m-valuing-the-2-year-old-ai-code-review-startup-at-550m/) |
| Unblocked | context for coding agents | $29 to $35 | not public | [pricing](https://getunblocked.com/pricing) (page) |
| Port | internal developer portal | $30 to $48 | $100M at $800M valuation (Dec 2025) | [pricing](https://port.io/pricing) (page), [TechCrunch](https://techcrunch.com/2025/12/11/port-raises-100m-at-800m-valuation-to-take-on-spotifys-backstage) |
| LinearB / Swarmia | engineering metrics | $29 to $59 / $45 to $55 | $50M Series B / $11M Series A | [LinearB](https://linearb.io/pricing), [Swarmia](https://swarmia.com/pricing/) (page) |
| DX | developer productivity | not public | acquired by Atlassian for about $1B (Nov 2025) | [TechCrunch](https://techcrunch.com/2025/09/18/atlassian-acquires-dx-a-developer-productivity-platform-for-1b) |
| Sourcegraph | code search and graph | enterprise only, from $16K a year | not public | [pricing](https://sourcegraph.com/pricing) (page) |
| Rosentic | cross-branch conflict checks for agents (nearest competitor) | $99 a month flat per team | not public | [GitHub](https://github.com/rosentic) (snippet) |

**Read-out.** Per-developer tooling sold to engineering orgs clearly clears $20 to $60 a month, with $30 to $50 the
middle for visibility and workflow tools. At HeadsUp's proposed $25, a 50 to 500 developer org is $15K to
$150K a year, inside budgets that Graphite, Port, LinearB and Sourcegraph already win. Market size: Gartner puts
AI code assistants at about $3.0 to $3.5B in 2025 and opened an "Enterprise AI Coding Agents" category in May
2026 ([press release](https://www.gartner.com/en/newsroom/press-releases/2026-05-20-gartner-says-the-market-for-enterprise-ai-coding-agents-is-entering-a-new-phase-of-expansion-and-competitive-realignment));
SlashData counts about 36.5M professional developers
([2025](https://slashdata.co/post/global-developer-population-trends-2025-how-many-developers-are-there)).

## What this does not prove
No company has paid for HeadsUp. The evidence shows the pain, the trend that makes it worse every month, and
an established price band for tools in the same budget line. The 4-week paid pilot in
[`business.md`](business.md) is the test of willingness to pay.
