<div align="center">

# HeadsUp

**Know what changed before you change it.**

A code graph for teams that ship with AI agents. Built on [SelfGraph](https://github.com/hydra-db/selfgraph) and [HydraDB](https://github.com/hydra-db/hydradb).

[![Live demo](https://img.shields.io/badge/live%20demo-headsup--graph.vercel.app-black)](https://headsup-graph.vercel.app)
[![Offline checks](https://github.com/MokiMeow/headsup/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)
[![Article](https://img.shields.io/badge/article-read%20the%20write--up-ff4d2e)](https://headsup-graph.vercel.app/article)
[![Diagrams](https://img.shields.io/badge/diagrams-seven%20explainers-ff4d2e)](https://headsup-graph.vercel.app/diagrams)
[![Walkthrough](https://img.shields.io/badge/live%20walkthrough-YouTube-ff4d2e)](https://youtu.be/rCnJo9ukVq0)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab)
![License: MIT](https://img.shields.io/badge/license-MIT-black)
![Tests: 59](https://img.shields.io/badge/tests-59%20passing-2ea44f)
![make eval: passing](https://img.shields.io/badge/make%20eval-passing-2ea44f)

**[Try it live, no login](https://headsup-graph.vercel.app/#preflight)** · **[Watch the launch film (2:40)](https://headsup-graph.vercel.app/headsup-film.mp4)** · **[Read the article](https://headsup-graph.vercel.app/article)** · **[See it in seven diagrams](https://headsup-graph.vercel.app/diagrams)** · **[Watch the live walkthrough](https://youtu.be/rCnJo9ukVq0)** · [Judging criteria, mapped to evidence](docs/HACKATHON.md) · [Results](#results) · [How it works](#how-it-works) · [Run it](#run-it) · [Reproduce every number](#reproduce-every-number) · [Repository map](#repository-map)

</div>

> **For judges.** Industry: software engineering orgs where many teams and their coding agents share one codebase.
> Documents: the code, pull requests and commits of a real repository, turned into one graph by SelfGraph in HydraDB.
> Benchmark: CrossCodeEval official Python test set (400 tasks, 211 real repos). Same LLM (gpt-6.1-sol), context capped
> at the vector context's token count per task. **HeadsUp 49.0% vs the benchmark's own vector RAG 39.5% exact match:
> +9.5 points (95% CI +5.8 to +13.3), p < 0.0001**, about 22k input tokens and 6 s per question for both, 4 ms of graph
> retrieval. Same contexts on HydraDB as on SQLite (50 of 50 byte-identical). Rerun: `make eval`.
> **Holds on a second model family:** rerun with gpt-6.3-astra on the same 400 tasks, declared before running
> ([`eval/PREREG_CCEVAL_MODEL2.md`](eval/PREREG_CCEVAL_MODEL2.md)): HeadsUp 51.5% vs vector 42.3%, **+9.3 points** (95% CI +5.5 to +13.3),
> 52 wins vs 15 losses, p = 6.5 × 10⁻⁶.
> **Cheaper per answer:** HeadsUp's answers use 23% fewer output tokens (median 27 vs 35), and the graph-only context
> is 40% smaller than vector RAG's (383 vs 636 tokens on average) while scoring at least as well (42.8% vs 39.5%).
> **Above published graph methods:** +9.5 points vs CodexGraph +6.7 and RANGER +6.8 to +8.5 over their own baselines.
> Each judging criterion mapped to its evidence: [`docs/HACKATHON.md`](docs/HACKATHON.md).

[![Watch the HeadsUp launch film (2:40)](docs/img/film-poster.png)](https://headsup-graph.vercel.app/headsup-film.mp4)

**Launch film, 2:40:** the problem, how the graph is built, a live briefing, the benchmark and how to rerun it. [Watch it](https://headsup-graph.vercel.app/headsup-film.mp4).

**On YouTube:** [the launch film](https://youtu.be/5AU-7Cq3kxM) and the [live walkthrough](https://youtu.be/rCnJo9ukVq0).

**Write-up:** [the full article](https://headsup-graph.vercel.app/article) (also on [DEV](https://dev.to/mohith/a-code-graph-got-my-ai-agent-95-points-more-cross-file-code-right-it-started-with-12-broken-5314)), and the [thread on X](https://x.com/smohiths/status/2132703090390565000).

<img alt="HeadsUp overview (light and dark themes, switch in the top bar)" src="docs/img/ui-overview-light.png">

## In one minute

Many teams now change one codebase at once, and each of them has coding agents writing fast. Nobody reads every
other team's PRs. You come back after three days, your agent edits a helper another team renamed yesterday, both
PRs pass review alone, and the merge breaks.

HeadsUp keeps a **SelfGraph code graph in HydraDB** of the codebase and of every change to it, and does two jobs from
that one graph:

1. **Agent context.** Give a coding agent the definitions its code really depends on in other files, found through
   the graph's declaration index instead of by text similarity. **This is the benchmark win: +9.5 exact-match points
   over the official vector RAG on CrossCodeEval's test set, same LLM, same token budget, p < 0.0001.**
2. **Pre-flight briefing.** Before a task starts, list the recent and still-open changes by other teams that reach
   the code the task will touch, each with its owner, date and the graph path that explains it. No LLM in the loop:
   **13 ms** per briefing with the graph loaded.

Agents get both through an MCP server (`preflight` for briefings, `cross_file_context` for live graph + vector
context). People get briefings from the CLI (`headsup brief`) and a Claude Code hook that briefs on every prompt. The web UI
runs live briefings and shows every recorded benchmark comparison side by side. The hosted site runs the same engine:
type any Django task on [Pre-flight](https://headsup-graph.vercel.app/#preflight) and it is briefed live from the graph
([`deploy/engine/`](deploy/engine/README.md)).

## In seven diagrams

Every diagram is generated from the saved results by [`scripts/make_diagrams.py`](scripts/make_diagrams.py), so it cannot
drift from `make eval`. All seven, with captions, are on the [diagrams page](https://headsup-graph.vercel.app/diagrams);
SVG sources and PNGs are in [`docs/diagrams`](docs/diagrams).

<img alt="How HeadsUp works: SelfGraph builds one graph in HydraDB; agents get agent context and pre-flight briefings" src="docs/diagrams/architecture.png">

<img alt="CrossCodeEval task 2793: vector RAG guesses from_dict, HeadsUp follows the import and gets from_json" src="docs/diagrams/task-2793.png">

<img alt="+9.5 exact-match points over the official vector RAG, 95% CI +5.8 to +13.3, 50 wins and 12 losses" src="docs/diagrams/benchmark.png">

<table>
<tr>
<td width="50%"><img alt="Merge pilot: silent breaks 12 to 1 with a briefing" src="docs/diagrams/merge-pilot.png"></td>
<td width="50%"><img alt="Collision radar: 22 PR pairs linked only by a call on SelfGraph" src="docs/diagrams/collision-radar.png"></td>
</tr>
<tr>
<td width="50%"><img alt="Speed and cost: 13 ms briefings, same token budget" src="docs/diagrams/speed-cost.png"></td>
<td width="50%"><img alt="Evaluation protocol: frozen design, official split, paired statistics, make eval" src="docs/diagrams/eval-protocol.png"></td>
</tr>
</table>

## Results

Every protocol was committed to git **before** its scored run ([`eval/PREREG*.md`](eval)). Statistics are paired
bootstrap (10,000 resamples) plus exact McNemar. `make eval` recomputes every number below from the saved raw runs
and fails if a checked number differs.

| What we tested | Benchmark | Baseline | HeadsUp | Gain (95% CI) | Verdict |
|---|---|---|---|---|---|
| **Agent context**: finish a line that depends on other files | [CrossCodeEval](https://github.com/amazon-science/cceval) official test set, 400 tasks, 211 repos | Official vector RAG: 39.5% exact match | **49.0%** | **+9.5 (+5.8 to +13.3)**, 50 wins / 12 losses, p < 0.0001 | **Graph wins** |
| Same, repos never seen during design | 272 of the 400 tasks | vector | | +8.1 (+3.7 to +12.5) | Holds |
| Which other PRs touch my task's code | [STALE](https://arxiv.org/abs/2609.25396), 205 Django PRs, no LLM | Hybrid BM25 + dense: P@5 39.4, nDCG 49.5 | P@5 **48.1**, nDCG **57.7** | P@5 +8.7 (+5.0 to +12.3), nDCG +8.2 (+3.9 to +12.2) | **Graph wins** (recall inconclusive) |
| Same task, held-out repos (v2 ranking) | pydantic, black, 250 PRs each | Hybrid | | pydantic recall +4.0, P@5 +13.4, nDCG +11.6; black recall +1.7, P@5 +3.6, nDCG +6.1 | **Graph wins**, all significant |
| Same task, a production monorepo | Sentry, 184 PRs, 5,080 files | Hybrid | | P@5 +2.2, nDCG +2.6; call-graph walk adds a significant +2.4 recall | Positive on every metric |
| Do coding agents still break the merge | STALE, 12 tasks, 36 agent runs | No briefing: 0 of 12 merges pass | **9 of 12 pass** | from 0 of 12 | **Briefings prevent the break** |
| Bug localization (fairness control) | SWE-bench Lite Django 114, SelfGraph issues 425 | Vector | | within noise of vector | Baseline confirmed strong |
| Same code on HydraDB as on SQLite | 50 CrossCodeEval tasks | | | 50 of 50 contexts byte-identical | Parity |
| Speed of a briefing | 205 Django briefings | 526 ms | **13.2 ms** | **39.9x faster**, all 205 outputs identical | |
| Speed of SelfGraph search (upstream patch) | pydantic graph, 120 queries | 74.0 ms | **7.6 ms** | **9.7x faster**, identical results | Ready for upstream |

The full write-up of each layer follows, with every confidence interval and a link to its raw results.

### Layer 6 (headline): CrossCodeEval, graph RAG beats the official vector RAG

[CrossCodeEval](https://github.com/amazon-science/cceval) (NeurIPS 2023) asks a model to finish a line of code that
depends on definitions in other files of the repository. It ships its own vector retrieval (OpenAI embeddings), which
we use exactly as released. 400 Python test tasks (seeded sample, 211 repos), gpt-6.1-sol, identical prompt, and
**the HeadsUp context is capped at the official vector context's o200k token count, task by task** (equal on 100
tasks; smaller on the rest by a median of 6 tokens, at most 77).

```mermaid
xychart-beta
    title "CrossCodeEval exact match, 400 official test tasks"
    x-axis ["No context", "Official vector RAG", "Graph only", "HeadsUp"]
    y-axis "Exact match (%)" 0 --> 60
    bar [26.8, 39.5, 42.8, 49.0]
```

| Context | Exact match | Edit similarity | Identifier match | Median input tokens | Median seconds |
|---|---|---|---|---|---|
| none (in-file only) | 0.268 | 74.9 | 0.312 | 21,350.5 | 6.4 |
| official vector RAG | 0.395 | 80.7 | 0.438 | 22,041.5 | 6.3 |
| graph only | 0.4275 | 82.0 | 0.470 | 21,800.5 | 6.2 |
| **HeadsUp (graph + vector)** | **0.490** | **84.4** | **0.535** | 22,044.5 | 5.9 |

- **HeadsUp vs official vector: +9.5 exact-match points (95% CI +5.8 to +13.3), 50 wins and 12 losses, McNemar
  p < 0.0001.** Edit similarity rose 3.6 points (CI +2.1 to +5.2). Zero failed calls across 2,000 rows.
- HeadsUp uses up to half the budget for declarations and fills the rest with top vector chunks. Adding vector chunks
  to graph-only context gained 6.25 points (CI +2.5 to +10.0). Graph alone gained 3.3 points over vector (CI -1.0 to
  +7.5), an inconclusive result.
- **Where the gain comes from:** the code graph's entity index. It records which file defines a name, lists class
  members and resolves imports, which a vector index has no notion of. Following `EXTENDS` edges changed 27 of 400
  contexts (2 wins, 0 losses there); overall that ablation is a tie (49.25% vs 49.0%).
- Robustness: with the upstream comment-removal regex the gain stays +9.5. On 272 tasks from repositories outside the
  development set it is +8.1 (CI +3.7 to +12.5).
- Graph-context construction on SQLite: median 4 ms, p95 13 ms per question.
- Design was fixed on 100 separate dev tasks and committed before any test task was built or any LLM call was made
  ([`eval/PREREG_CCEVAL.md`](eval/PREREG_CCEVAL.md)). The file being completed is never indexed.
- **HydraDB parity:** on a seeded subset of 50 test tasks from 47 repositories, HydraDB produced byte-identical
  `graph_only` and `headsup` contexts on all 50 ([parity results](eval/results/layer6_hydradb_parity.json)).
  HydraDB retrieval: median 18.5 ms, p95 131 ms. Every context's SHA-256 is in
  [`eval/results/layer6_context_manifest.json`](eval/results/layer6_context_manifest.json).
- The UI's *Agent context* page shows all 62 tasks where the two contexts disagreed, side by side, not a curated few.

<img alt="Agent context: every disagreement, side by side" src="docs/img/ui-context-light.png">

### Layer 1: which other PRs touch the code of my task? (no LLM)

[STALE](https://arxiv.org/abs/2609.25396) pairs real Django PRs that changed the same code. Given one PR's task text,
rank the other 204: did we put the overlapping ones on top?

| Method | Recall@5 | Precision@5 | nDCG@10 |
|---|---|---|---|
| Hybrid vector search (BM25 + bge-small, RRF) | 28.9 | 39.4 | 49.5 |
| **HeadsUp (hybrid + SelfGraph code graph)** | **31.62** | **48.1** | **57.7** |
| Oracle ceiling | 59.1 | 84.7 | 100 |

Precision@5 +8.7 points (95% CI +5.0 to +12.3) and nDCG@10 +8.2 (+3.9 to +12.2), both significant. Recall@5 was the
preregistered primary measure; its +2.7 was inconclusive (CI -0.8 to +6.1). The [corrected run](eval/RESULTS.md) had
30.82% recall@5 on **both SQLite and HydraDB**.

**Replicated on pytest** (250 PRs, 91 authors, protocol committed before data was fetched): precision@5 +5.5
(+2.7 to +8.5) and nDCG@10 +5.5 (+2.8 to +8.3), both significant; recall@5 +0.9, not significant.
[Full results](eval/RESULTS_L1_PYTEST.md).

**Then tested on held-out repositories.** A second ranking, v2, fuses BM25, dense embeddings and the code graph side
by side. It was picked from three candidates on Django and pytest only, by a rule committed before any candidate was
scored ([protocol](eval/PREREG_L1_MULTI.md)), then scored once on repositories it had never seen:

| Held-out repository | Recall@5 (primary) | Precision@5 | nDCG@10 | MRR |
|---|---|---|---|---|
| black | **+1.7** (+0.9 to +2.6) | **+3.6** (+0.8 to +6.4) | **+6.1** (+4.2 to +7.9) | +1.5 (-2.5 to +5.5) |
| pydantic | **+4.0** (+2.4 to +5.6) | **+13.4** (+10.5 to +16.4) | **+11.6** (+9.0 to +14.1) | **+8.4** (+4.5 to +12.3) |
| Sentry (production monorepo) | +0.6 | +2.2 (+0.0 to +4.3) | +2.6 | +2.4 |

Points over hybrid; bold is significant. pydantic is a clean hold-out; black's v1 numbers were seen before the v2 rule
was written. Sentry: 184 qualifying PRs from 51 authors, 5,080 files (5,029 Python), indexed in 75 minutes. Pairwise
tables: [v1 vs hybrid](eval/results/layer1_all_repos.json), [v2 vs hybrid](eval/results/layer1_all_repos_v2_flat_vs_hybrid.json).

**Does walking the call graph help?** Declared before it ran, the walk was turned off inside v2 on all five
repositories ([results](eval/results/layer1_v2_walk_ablation.json)):

| Walk on minus walk off | Recall@5 | Precision@5 | nDCG@10 |
|---|---|---|---|
| Django | -1.5 (-3.5 to +0.3) | -0.9 (-2.3 to +0.6) | -0.4 (-1.4 to +0.6) |
| pytest | -0.6 (-1.3 to -0.1) | -0.6 (-1.4 to +0.2) | -0.8 (-1.4 to -0.2) |
| black | +0.1 (-0.2 to +0.4) | -0.6 (-1.3 to +0.2) | -0.8 (-1.2 to -0.3) |
| pydantic | -0.2 (-0.5 to +0.2) | -0.3 (-1.4 to +0.7) | -0.3 (-0.9 to +0.2) |
| **Sentry** | **+2.4 (+0.8 to +4.3)** | **+2.7 (+0.7 to +5.1)** | **+1.9 (+0.3 to +3.7)** |

On the four libraries the gain comes from SelfGraph's code entities, which map task text onto real functions, classes
and files; following call edges adds nothing or slightly hurts. On Sentry, the largest codebase with the most teams,
the walk helps on all three metrics. One repository is not a rule, but it is the case the walk was built for.

### Layer 2: does a briefing stop a coding agent from breaking the merge? (36 agent runs)

| Condition | Passed after merge | Silent break | Merge conflict |
|---|---|---|---|
| No briefing | 0 of 12 | 12 | 0 |
| Vector briefing | 10 of 12 | 1 | 1 |
| HeadsUp briefing | 9 of 12 | 1 | 2 |

Agents without a briefing broke every merge; with a HeadsUp briefing 9 of 12 merged cleanly against Django's real test
suite. In these STALE tasks the ticket names the helper, so a vector briefing also finds it (10 of 12); the graph's
edge shows when the link is only a call path, as in the live scan below. n = 12, one run each.
Merges are graded against Django's real test suite ([protocol](eval/PREREG_LAYER2.md)).

### Layers 4 and 5: fairness controls on bug localization

To show the vector baseline is strong and the comparison fair, we also ran a task where text similarity is already
enough. Same model per comparison, 8,000-token contexts, function recall@5.

| Benchmark | Vector | HeadsUp | Difference (95% CI) |
|---|---|---|---|
| SWE-bench Lite Django, all 114 issues (gpt-6.1-sol) | 94.1% | 92.2% | -2.0 (-5.9 to +2.0) |
| Same, gpt-6.3-astra replication | 96.6% | 96.6% | 0 |
| SelfGraph's own issues, all 425 | 67.1% | 66.3% | -0.7 (-2.8 to +1.4) |

Both methods land within noise of each other, which tells us where the graph's value is: in *connections*
(definitions, imports, related changes), where it wins by +9.5 points, not in plain text lookup. A second finding: the
issue text alone finds the right Django file 93.9% of the time, so benchmarks on famous repos largely measure what the
model remembers; on SelfGraph's own issues, issue-only reaches 38.0% and retrieval lifts it to 67%.

### Live: open PRs on SelfGraph itself

A read-only scan of 47 open PRs on [hydra-db/selfgraph](https://github.com/hydra-db/selfgraph) (166 overlapping
pairs) found **22 pairs linked only by a call, construct or inherit edge, with no shared source file**: a file-overlap
check never sees them. Each comes with the exact call path; a hand review of both diffs for all 22 flagged 2 for a
closer look
([review](docs/live/hidden-pairs-review.md), [saved scan](docs/live/hydra-db-selfgraph.md)). The whole scan (fetch,
index, ingest, compare) took 85 s.

<img alt="Collision radar on SelfGraph's open PRs" src="docs/img/ui-radar-light.png">

### Cost and latency per question

| | Input tokens (median) | Seconds per question (median) | Retrieval |
|---|---|---|---|
| CrossCodeEval, official vector RAG | 22,041.5 | 6.3 | precomputed by the benchmark |
| CrossCodeEval, HeadsUp | 22,044.5 | 5.9 | graph 4 ms (p95 13 ms) on SQLite, 18.5 ms on HydraDB |
| Pre-flight briefing | 0 (no LLM) | 0.013 with the graph loaded, 1.4 s from a cold CLI | |
| Layer 1 ranking | 0 (no LLM) | about 0.07 (v2) | |

LLM runs went through a ChatGPT subscription, so we report tokens and seconds, not dollars. Every arm, with p90s:
[`docs/cost.md`](docs/cost.md).

## How it works

```mermaid
flowchart LR
    subgraph Ingest
        R[Git repo<br/>any commit] -->|code.index| G
        P[PRs, commits,<br/>open branches] -->|insert.text<br/>Change entities| G
    end
    G[(SelfGraph graph<br/>in HydraDB or SQLite)]
    subgraph Query
        T[Task text or<br/>code being written] --> S[Seed: identifiers +<br/>entity search]
        S --> W[Walk CALLS /<br/>CONSTRUCTS / EXTENDS]
        G --> S
        G --> W
        W --> B[Pre-flight briefing<br/>changes + paths]
        S --> C[Agent context<br/>declarations + vector]
    end
    B --> O[CLI · MCP · Claude Code hook · Web UI]
    C --> O
```

| HeadsUp needs | SelfGraph / HydraDB feature used |
|---|---|
| A graph of the codebase | `code.index()` (incremental, per commit): Django, 869 files, 30,000+ entities, `CALLS` / `CONSTRUCTS` / `EXTENDS` / `IMPORTS` edges |
| Changes as citable facts | `insert.text(facts=..., event_time=..., replace_source=True)`: every PR is a `Change` entity with `TOUCHES` edges to the functions it edits and `OWNED_BY` its team, its text kept as the source |
| "What changed since I was away" | the event time on each `TOUCHES` relation (`--since`, MCP `since=`) |
| Map a ticket to real code | name index from `entities.iterate`, plus `search(kinds=["entity"])` |
| What a change can reach | `neighbors(depth, direction, types=[CALLS, CONSTRUCTS, EXTENDS])`, `code.impact()` |
| Explain every item | `find_path()` over call edges, shown in the briefing |
| One codebase, laptop or org server | `HydraDBStore` (Docker `hydradb:0.5.0`) for the shared graph, `SQLiteStore` on a laptop |
| Agents ask for it themselves | MCP server (`preflight`, `cross_file_context`) and a Claude Code `UserPromptSubmit` hook |

A briefing, from the CLI or the UI:

```
$ python -m headsup.cli brief "Add a text_preview(html, n) helper in django/utils/html.py, reusing strip_tags." --since 2025-09-01
1. [merged, 2025-11-19] utils team: Fixed #36737 -- Escaped C1 control characters in escapejs. (PR #20183)
   why it reaches your task: your task names django/utils/html.py, and this change edits that file
3. [merged, 2026-02-03] contrib/admin team: Fixed #36127 -- Fixed to display whitespace in object str in admin. (PR #19105)
   why it reaches your task: conditional_escape -> format_html -> get_deleted_objects.format_callback
Not found in the code graph: text_preview
```

<img alt="Pre-flight briefing with call paths" src="docs/img/ui-preflight-light.png">

Deeper: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) (data flow, ranking, caches) and [`docs/hydradb.md`](docs/hydradb.md) (running on HydraDB).

### Speed

| | Before | After | Speedup | Output |
|---|---|---|---|---|
| Briefing, graph loaded | 526 ms | **13.2 ms** | **39.9x** | all 205 identical |
| Fresh CLI / hook process | 10.8 s | **1.4 s** | **7.6x** | all 205 identical |
| SelfGraph `search` (upstream patches) | 74.0 ms | **7.6 ms** | **9.7x** | identical on 120 queries |

Found by profiling, each checked output for output: one in-memory path search instead of about 55 `find_path` queries
per briefing; an `INDEXED BY` hint for a SQLite read that scanned 139,749 rows to find 16; an exact rewrite of
SelfGraph's seed scan; and a snapshot of the prepared indexes, reused until the graph's write token changes.
[How each was found and checked](docs/speed.md).

### Contributions back to SelfGraph

Two performance patches for SelfGraph's search, with tests, both passing SelfGraph's own precheck
([`docs/upstream.md`](docs/upstream.md), patches in [`docs/upstream/`](docs/upstream)):

| Patch | Change | Search median |
|---|---|---|
| `0001-sqlite-label-scan` ([#1631](https://github.com/hydra-db/selfgraph/issues/1631)) | SQLite label scans read the existing `nodes_label` index instead of every node | 74.0 to 27.0 ms (2.7x) |
| `0002-seed-scan-tables` ([#1632](https://github.com/hydra-db/selfgraph/issues/1632)) | Seed scoring reads per-term postings instead of looping over every entity | 27.0 to 7.6 ms (9.7x total) |

Checked against every open and closed SelfGraph issue and PR for duplicates, and test-merged with the open PRs that
touch the same files (no conflicts). Filed upstream as [selfgraph#1631](https://github.com/hydra-db/selfgraph/issues/1631)
and [selfgraph#1632](https://github.com/hydra-db/selfgraph/issues/1632), following SelfGraph's issue-first process. A maintainer reproduced both slowdowns and approved them; the fixes, now
covering both the Python and TypeScript SDKs, are **both merged** into SelfGraph: [selfgraph#1637](https://github.com/hydra-db/selfgraph/pull/1637)
and [selfgraph#1638](https://github.com/hydra-db/selfgraph/pull/1638).

## Run it

```bash
make setup        # venv, pinned SelfGraph checkout, requirements.txt deps
make test         # 59 offline unit tests
make eval         # replay saved runs and recheck the published numbers, no model calls
make index        # index Django for live briefings
python -m headsup.cli brief "your task" --since 2026-12-01 --store sqlite
python -m headsup.cli brief "your task" --ranking v2 --store sqlite   # the held-out-winning ranking
python -m headsup.web                                    # UI on http://127.0.0.1:8765
python scripts/own_repo.py /path/to/repo --since 2026-11-01 --task "your task"   # any git repo
```

Windows PowerShell: `.\eval.ps1 -Target eval` runs the same targets. HydraDB: [`docs/hydradb.md`](docs/hydradb.md)
(one Docker command), then `--store hydradb`. Claude Code hook: [`integrations/claude-code.example.json`](integrations/claude-code.example.json).

## Reproduce every number

| Target | What it does | Model calls |
|---|---|---|
| `make eval` | Replays Layers 1, 2 (regraded against Django's real tests) and 4 from saved runs, then `scripts/verify_results.py` recomputes every later result and fails on any difference | none |
| `make layer6` | Rescores the 2,000 CrossCodeEval rows | none |
| `make parity-check` | Compares HydraDB and SQLite contexts by hash | none |
| `make eval-fresh-l6` | Rebuilds Layer 6 from scratch: 2,000 calls across five arms | Codex CLI |
| `make eval-fresh` | Reruns Layers 1 to 4 from scratch | Codex CLI |

Tested from a fresh clone on Windows: `make eval` exits 0 and the verifier passes. Every input is pinned by commit or
SHA-256 ([`eval/manifest.json`](eval/manifest.json), [`scripts/fetch_data.py`](scripts/fetch_data.py)). With the local
benchmark contexts present the verifier runs 1,430 checks; from a fresh clone it runs the 280 that need no third-party code. CI runs the offline tests on every push. Step by step:
[`docs/reproduce.md`](docs/reproduce.md).

## Who pays for it

**The buyer is whoever owns AI adoption and engineering throughput**: the CTO or VP Engineering who signs for agent
seats and the token bill, the platform or developer-experience lead, the AI enablement lead, and FinOps for AI spend.
They pay for three things HeadsUp measures:

| They want | HeadsUp's evidence |
|---|---|
| **More from every token** | Same context budget, same model: 49.0% vs 39.5% correct cross-file completions, about 24% more useful output per token, with 23% fewer output tokens per answer. The graph-only context is 40% smaller than vector RAG's and scores at least as well. Briefings use no model tokens at all |
| **Faster developers** | Half of developers lose 10+ hours a week finding information across services and teams (Atlassian, 3,500 devs). A briefing answers "what changed here, who owns it, why does it reach my task" in 13 ms |
| **Less wasted work** | Heavy AI adopters merge 98% more PRs with 91% longer reviews (Faros). Without a briefing, agents broke 12 of 12 merges in our pilot; with HeadsUp, 9 of 12 merged cleanly |

**Early interest:** after a demo, a senior engineer at Infosys said their team should adopt this kind of tool internally. Engineers at Cloudflare and Amazon (SDE 2) recognised the cross-team breakage problem from their own work.

**Why now:** agents started over 40% of GitHub PRs by September 2026, up from 17% in March; in 40% of repositories
with agent PRs, two are open at once, and cross-agent pairs conflict textually 42% of the time.

**Who first:** AI-native product companies with 50 to 500 developers, then enterprises with monorepos, regulated
industries that need every change traced to an owner, large open-source projects and agencies working in client
codebases. Teams already pay $20 to $60 per developer per month for adjacent tools (Graphite, CodeRabbit, Unblocked,
Port, LinearB). DX sold to Atlassian for about $1B.

**Start with a $2,000 two-week paid pilot** to benchmark agent context on the buyer's own repository.
The MCP server and PR scans are free to self-host under MIT. The proposed managed deployment costs $10 per
developer per month for hosting, maintenance, per-repository evaluation and support.

See [pilot terms and break-even](docs/business.md). Every market figure with its
source: [`docs/market-evidence.md`](docs/market-evidence.md).

## Repository map

| Path | What is there |
|---|---|
| [`headsup/`](headsup) | The product. `cli.py` (`brief`), `brief.py` (briefing), `codegraph.py` (graph load, seeds, walk), `context.py` (agent context), `rank.py` (v2 ranking), `changes.py` / `prs.py` (changes into the graph), `store.py` (SQLite / HydraDB), `fastseed.py` + `snapshot.py` (the speedups), `mcp_server.py`, `hook.py`, `web.py` |
| [`ui/`](ui) | The web UI: one `index.html`, every number read from [`ui/data/facts.json`](ui/data/facts.json), checked by `tests/test_ui_facts.py` |
| [`eval/`](eval) | Benchmark runners (`run_cceval.py`, `run_layer1.py`, `run_layer2.py`, `run_layer4.py`, `run_swebench.py`), preregistrations (`PREREG*.md`), write-ups (`RESULTS*.md`) and raw results in [`eval/results/`](eval/results) |
| [`scripts/`](scripts) | Data fetch and the `make` driver (`fetch_data.py`), the verifier (`verify_results.py`), parity, speed benches, live and own-repo scans, UI data export |
| [`deploy/`](deploy) | The hosted site and engine: `scripts/build_vercel.py` builds it for Vercel, plus a Dockerfile for other hosts |
| [`tests/`](tests) | 59 offline tests covering scoring, replay, briefing, context building, exact-speedup checks, snapshot invalidation and UI facts against raw results |
| [`data/`](data) | Pinned task lists: CrossCodeEval dev/test splits, PR sets for black, pydantic, pytest, Sentry, SelfGraph issues |
| [`docs/`](docs) | Architecture, HydraDB setup, speed, cost, business case, market evidence, upstream patches, live scans, judges' FAQ, submission text |
| [`integrations/`](integrations) | Claude Code hook config |
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | Syntax check and offline tests on every push |

## Scope

- Django has no CODEOWNERS, so Django teams are derived from the app a PR touches; the live SelfGraph scan uses real
  authors.
- LLM layers ran on gpt-6.1-sol, replicated on gpt-6.3-astra, through a subscription, so cost is reported in tokens and
  seconds.
- The headline run used SQLite; HydraDB returns byte-identical contexts on the 50-task parity set.
- `headsup brief --ranking v2` runs the held-out-winning ranking; its parity with the evaluated run is checked on all
  205 Django queries ([check](eval/results/rank_v2_check.json)).
- Two SelfGraph issues in `data/sgloc/instances.jsonl` quoted fake example API tokens; they are replaced with
  `<redacted-fake-token>` so the repository passes GitHub secret scanning.

## License

[MIT](LICENSE).
