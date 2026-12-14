# How HeadsUp builds a briefing

HeadsUp ranks changes against a task using a snapshot of the code. A briefing answers
"which changes should I read first?" A high score measures overlap. It gives no
probability of a merge conflict. No model runs in the briefing path.

```text
Django snapshot -> code.index -> SelfGraph on HydraDB or SQLite
                                    |                ^      |
                                    v                |      |
PR patch -> touched_names -> match indexed IDs       |      |
                                    |                |      |
PR text + owner + date ------------>+-> insert.text -+      |
                                                            |
                        +-----------------------------------+
                        v                                   v
                   CodeGraph.load                      graph_pool
                   names and files                     change targets
                        |                                   |
task -> identifiers + search -> seeds -> walk -> distances  |
                                                    |       |
                                                    v       v
                                                  rank -> explain
                                                             |
                                          CLI / MCP / hook / web
```

## What gets stored

[The indexer](../scripts/index_django.py) calls SelfGraph `code.index` on
`vendor/django-snap` with Python enabled, a 2,000-file cap and exclusions including
tests and docs. [The store adapter](../headsup/store.py) selects the local HydraDB
Bolt endpoint or a SQLite file. The Django writers and readers must use the same
store and namespace (`django` by default).

[Change ingestion](../scripts/ingest_changes.py) reads STALE-bench PRs. For each
eligible Django Python file, [the patch parser](../headsup/prs.py) takes names from
hunk context and changed class or function definitions. It matches the final name
component within that file and includes the indexed file itself. A new symbol may
therefore produce only file evidence. Two methods with the same name in one file
can both match.

The writer calls `insert.text` with explicit facts and replaces source `pr/<number>`
on reingest. The source contains the title, up to 3,000 characters of cleaned query
text and a file list. The base commit's Git committer timestamp supplies `event_time`
when available. This approximates branch start. It cannot establish merge time.

| Kind | Type | Meaning in HeadsUp |
| --- | --- | --- |
| Entity | `File` | Repository path, for example `file:django/utils/html.py`. |
| Entity | `Function`, `Method`, `Class` | Declaration with a path and qualified name. The reader retains display name, line range and signature when present. |
| Entity | `Change` | PR key and title. Django ingestion also records number, Python files and state `merged`. |
| Entity | `Team` | Simulated owner based on the most frequently touched Django app. |
| Entity | `Person` | Author in the separate [live PR demo](../scripts/live_repo.py). |
| Relation | `TOUCHES` | Change to indexed file or declaration. |
| Relation | `OWNED_BY` | Change to Team in Django, or Person in the live demo. |
| Relation | `CALLS`, `CONSTRUCTS` | Caller to callable or constructed type. |
| Relation | `EXTENDS` | Derived class to base class. |
| Index structure | `CONTAINS`, `IMPORTS`, `REEXPORTS` | Structural and module links in SelfGraph. The briefing walk excludes these. |

[The graph reader](../headsup/changes.py) asks for up to 1,000 outgoing neighbors per
Change across both PR relations. It recognizes Team as owner, groups other neighbors
by path and takes the latest dated TOUCHES relation as the change day. The live demo
builds its own in-memory changes with author and creation date. Feeding Person edges
to the Django reader would misclassify owners as targets.

## From task to ranked evidence

1. [CodeGraph.load](../headsup/codegraph.py) streams declarations into sets of IDs
   keyed by lowercase leaf name, lowercase qualified name and file path. It loads
   File entities separately. Keeping sets preserves ambiguous matches.
2. **Seeds.** Backticks, Python paths, dotted names, snake case and camel case give
   candidate identifiers. Direct paths require `django/`. Dotted lookup tries the
   longest module prefix first, checking `.py` then `/__init__.py`. A resolved module
   can supply a file seed when the member is missing. Bare and qualified lookups cap
   fanout at eight. Briefings also try non-stopword prose names of at least six
   characters with at most four hits, excluding methods. Entity search adds up to
   ten hits from the first 500 characters. Explicit matches retain priority.
3. **Walk.** Seeds start at distance zero. Each non-file seed gets a cached,
   bidirectional two-hop neighborhood over CALLS, CONSTRUCTS and EXTENDS, limited
   to 300 neighbors. Keep the shortest distance. Declarations in seed files are
   at most distance one even with traversal disabled.
4. **Rank.** [brief](../headsup/brief.py) uses stored targets or parses the patch.
   Each reached target contributes `1 / (1 + distance)`. Each touched seed file adds
   0.5 once. Editing a named function in its seed file scores 1.5 when the file ID
   itself is unreached. Tier 0 touches any non-search seed, including a file.
   Tier 1 touches a declaration at distance zero to two. Tier 2 covers the rest.
   Sort by ascending tier, descending score, then change key. Keep scores of at
   least 0.5 and return up to five by default. Suppression includes positive
   matches below threshold and those displaced by the limit.
5. **Explain.** Only retained changes get explanations. A named symbol wins over
   a named file. Otherwise the reader tries the first six seeds (skipping files)
   against up to six sorted declaration targets. The shortest path found within
   three steps gets the "reached in N call steps" label. Steps may include
   construction and inheritance. Fallbacks are a matching seed, shared file, then
   "weak link". A same-file distance alone never proves a call.

## Entry points and freshness

| Entry point | Lifetime and behavior |
| --- | --- |
| [CLI](../headsup/cli.py) | Loads per invocation. `brief` emits text or JSON. `impact` queries incoming impact separately. |
| [MCP](../headsup/mcp_server.py) | The read-only stdio tool `preflight(task, max_items, since)` caches graph and pool on first use. Defaults to HydraDB. |
| [Claude Code hook](../headsup/hook.py) | `UserPromptSubmit` reads stdin, skips slash commands and prompts under 40 characters, and prints up to three matches inside `<headsup-preflight>`. Defaults to SQLite. |
| [Change Radar](../headsup/web.py) | Local HTTP server on port 8765 by default. A lock serializes access to the shared event loop. `POST /api/brief` returns ranked JSON. Status and saved results are separate GETs. Exported examples are static. |

CLI `--changes` or MCP/hook `HEADSUP_CHANGES` selects a JSON pool. Otherwise these
readers and the web engine prefer graph changes and fall back to STALE-bench on an
empty pool. Those fallback PRs have state `recent` and no date. CLI and MCP compare
the first ten date characters against an inclusive ISO day. A cutoff drops undated
entries. Team labels describe owners. The ranker has no caller-team exclusion.

## CrossCodeEval context retrieval

[Layer 6](../eval/cceval_ctx.py) reuses CodeGraph without the PR pool or briefing
scores. For each uncached task, the driver force-checks out a pinned revision in a
dedicated clone, removes the current file, indexes the remaining Python files
(limit 3,000), loads declarations and restores the checkout after retrieval.
Use disposable clones. An interrupted run can leave a file absent.

1. Parse the prefix before the cursor, including relative imports, aliases and
   parenthesized lists. Resolve modules by exact path, then shortest matching
   suffix for nested source roots. Prefer a top-level declaration over a submodule.
2. Infer variable and field types from annotations and constructor-like assignments.
   Follow the final receiver chain through module declarations and class members.
   For `self`, `cls` or `super()`, consider typed fields or enclosing bases. These
   are text heuristics. Dynamic bindings and shadowing can give incorrect targets.
3. Give the receiver target or resolved bases 1,000 points. Weight other uses by
   `1 / (1 + lines_back / 8)`, tripling declaration hits. Imported entities get
   another 0.2. Among the top six candidates, classes pass half their score to
   indexed direct bases via outgoing EXTENDS. The no-edges arm skips that step.
4. Sort by decreasing score then ID. Omit the current file. Module outlines include
   package imports, constants and declaration headers. Classes include attributes,
   direct member headers and up to 20 initializer field lines. Functions contribute
   up to ten lines.
5. Count the released vector context with `o200k_base`. This sets the per-task
   budget. `pack` checks formatted lines including paths and separators. `hybrid`
   takes a graph prefix up to half the budget, then adds released vector chunks
   in order, stopping at the first line that would overflow. The fixed heading
   can exceed budgets smaller than the heading itself.

The dev proxy measures whole-word coverage of distinct ground-truth identifiers,
excluding keywords, builtins, `self` and `cls`. It returns no score for an empty
denominator. We use [our reimplementation of the CrossCodeEval metrics](../eval/run_cceval.py). It compares the first nonblank
completion line with the answer. The paired bootstrap resamples task differences
with seed 42. The [exact McNemar test](../eval/run_layer4.py) uses discordant pairs.

## Measurements and failure modes

These are saved measurements from different workloads. Their timers cover
different operations.

| Workload | Reported result | Source |
| --- | --- | --- |
| Django snapshot and loaded briefing | 869 files, over 30,000 entities, briefings took under 2 s in our saved examples | [README](../README.md) |
| Layer 1 HydraDB v2fix graph arm | 474.3 ms median retrieval across 205 queries | [Cost table](cost.md) |
| Layer 5 HeadsUp | 40 ms median and 90 ms p90 retrieval, 7.1 s median and 9.8 s p90 run time across 147 questions | [Cost table](cost.md) |
| CrossCodeEval Python | Graph-context construction on SQLite took 4 ms at the median and 13 ms at p95. This excludes loading declarations and vector retrieval. On the 50 parity tasks, HydraDB retrieval took 18.5 ms at the median and 131 ms at p95. On this laptop, indexing a repository snapshot took a median of about 1 s on SQLite and about 59 s on HydraDB. | [README](../README.md) |
| CrossCodeEval exact match, 400 paired tasks | Vector 39.5%, graph 42.8%, hybrid 49.0%. Hybrid versus vector gained 9.5 points, 95% interval +5.8 to +13.3 | [README](../README.md) |

- **Missing results.** Check the store, namespace, indexed file counts, unresolved
  names and date cutoff. A capped walk or unmatched patch can hide a real overlap.
- **Stale results.** Reindex changed code, refresh PR sources and restart long-lived
  readers. Loaded name maps, neighborhoods and pools have no automatic invalidation.
- **Unavailable backend.** Search and walk failures can abort a briefing. The hook
  exits successfully without injecting context on errors. Web request failures can
  return HTTP 500. A failed path lookup falls back to weaker evidence. A failed
  base lookup contributes no inherited score.
- **Stale benchmark output.** The context driver skips existing task files. Keep
  experimental outputs separate and check the [protocol](../eval/PREREG_CCEVAL.md)
  before comparing arms.
