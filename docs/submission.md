# HeadsUp | Prove It: the HydraDB Hackathon

**Industry** | Developer tools for software teams that share a codebase.

## The problem and the buyer

Your ticket says to reuse a helper. Another team has an open pull request that renames it. Your tests pass on your branch. After the merge, the first call fails.

[Platform and developer experience leads](business.md) pay for CI and own the rollout of coding agents. They're the proposed buyers. The team plan would cost $25 per active developer per month. We haven't tested that price with customers.

## Before the first edit

Paste a ticket into Change Radar or call [`preflight` over MCP](../headsup/mcp_server.py). HeadsUp lists open or recent changes worth reading, with the owner and the reason each one came up. The [CLI](../headsup/cli.py) and MCP tool can filter by date. A [Claude Code hook](../headsup/hook.py) can add the briefing automatically.

On [SelfGraph's own open PRs](live/hydra-db-selfgraph.md), PR #1439 changed `as_input`. PR #1362 changed `check_settings`, which calls it. The authors edited different files. Across 32 open PRs, HeadsUp found 31 overlapping pairs. In 6 pairs a direct call connected changes with no shared source file. These are leads for review. We didn't merge the PRs or test for breakage.

## How HydraDB and SelfGraph fit

SelfGraph's [`code.index()`](../scripts/index_django.py) builds the code graph. [`HydraDBStore`](../headsup/store.py) keeps that graph and PR history together on a shared node. SQLite is the local option.

[Ingestion](../scripts/ingest_changes.py) calls `insert.text` with the PR text, explicit facts and `event_time`. Each `Change` links to files and declarations through `TOUCHES` and to a team through `OWNED_BY`. Django teams are simulated from app paths. The date comes from the base commit and approximates when work began. We don't know the merge date.

[HeadsUp](../headsup/codegraph.py) resolves names in the ticket and searches for matching entities. `neighbors` follows `CALLS`, `CONSTRUCTS` and `EXTENDS` in both directions. [`find_path`](../headsup/brief.py) explains connections. The briefing labels file and text matches separately. The CLI's `impact` command uses `code.impact` to list callers.

## Benchmark results

- **[Layer 1](../eval/PREREG.md), file overlap.** On 205 Django PRs, adding the graph to hybrid search raised recall@5 from 28.9% to 31.6%. The primary gain was inconclusive (95% CI for the difference, -0.8 to +6.1 points). Precision@5 rose from 39.4% to 48.1% (+5.0 to +12.3 points). Turning off the walk preserved the gain. These are the [original results](../eval/RESULTS.md), before a case-matching fix.
- **[Layer 2](../eval/PREREG_LAYER2.md), merge tests.** On 12 constructed Django renames, 0 of 12 passed after merge without a briefing, 10 with hybrid search and 9 with HeadsUp. One run per condition per task. This pilot can't distinguish the retrieval methods.
- **[Layer 3](../eval/PREREG_SWEBENCH.md), file retrieval without an LLM.** Both methods found the correct file in the top 5 on 21 of 29 [saved issues](../eval/results/swebench_sqlite_per_instance.jsonl). Only 29 of 114 are available.
- **[Layer 4](../eval/PREREG_LAYER4.md), SWE-bench Lite.** On early rows the model picked the right Django file about 95% of the time from the issue alone. That suggests memorization. On 102 eligible issues, gpt-6.1-sol gets up to 8,000 tokens of code from either method. We check how many changed functions appear in its top 5 guesses. [L4: HeadsUp vs vector function recall@5, 95% CI for difference] [L4 replication: same metrics for gpt-6.3-astra]
- **[Layer 5](../eval/PREREG_SGLOC.md), SelfGraph issues.** Same test on pre-fix code using issue text only as the query. [L5: eligible count, HeadsUp vs vector function recall@5, 95% CI for difference]

## Cost and replay

With the graph loaded, a briefing takes about 1 to 4 seconds and makes no LLM call. The model tests used a subscription with no per-question bill. [L4 cost: median tokens and seconds per question by arm] [L5 cost: median tokens and seconds per question by arm]

After setup, [`make eval`](reproduce.md) replays saved Layers 1 to 4 without new model calls. It exits nonzero for incomplete coverage.
