> Original build plan, kept for history. It was written before any run; the README and eval/ hold the results.

# HeadsUp: build plan (draft for review)

Working name: HeadsUp. Hackathon: HydraDB "Prove It" (ends 2026-12-15 03:30 UTC, submit by 01:30 UTC).
Brief: build on SelfGraph, pick an industry, beat vector RAG on a public benchmark.
Industry: software engineering orgs (multi-team product development with AI coding agents).
Full research: `../Well-let-s-c-/research/preflight-brief.md`.

## Product in one line
Before a developer or coding agent starts a task, HeadsUp tells it what other teams changed or have in
flight in the code the task reaches (directly or through the call graph), which docs went stale, and
who to ask. It runs again at PR time. Every line has a path and a citation.

## Constraints
- Solo, about 18 hours left.
- No paid LLM API. Query-time briefing must be deterministic (no LLM). Agent runs, if any, go through
  the user's ChatGPT/Codex subscription (rate limited).
- Laptop: 16 GB RAM, about 4 to 5 GB working budget. HydraDB needs Docker/WSL (2 to 4 GB).
- Windows 11, Python 3.12, Node 26.

## Architecture
- `headsup/` Python package.
  - `ingest/`: code index of Django via `selfgraph code index`; PR ingest from STALE `patches/django/pr*/`
    (meta.json title/body/files, code.patch hunks mapped to indexed symbols); teams from CODEOWNERS-style
    path map (Django has none: derive "teams" from top-level app dirs, labelled as simulated).
  - `schema.py`: Team, Person, PullRequest, State, Doc; relations TOUCHES (PR to symbol), HAS_STATE
    (max 1, supersede, event_time), OWNS, DESCRIBES (Doc to symbol).
  - `brief.py`: task text to seeds (identifier and name matching via SelfGraph search/find), blast
    radius with `code.impact` in and out (depth 2 to 3, hubs skipped), in-flight and recent PRs touching
    the radius, HydraDB `algo.SPpaths` for the "why" path, stale docs, owners, `check_answerable` for
    gaps. Ranked, capped at 5 items, suppressed items listed.
  - `mcp_server.py`: tools `brief_task`, `brief_files`, `impact_of_diff`; plus Claude Code / Codex config.
- Store: SelfGraph with HydraDB (Docker `ghcr.io/hydra-db/hydradb:0.5.0`). Dev and fallback: SQLite
  store, same API, switched by config.
- UI: small Vite + React page "Change Radar": task box, briefing card with paths and citations,
  time slider using `as_of`. Neutral palette plus one accent.

## Evaluation: SUPERSEDED by `eval/PREREG.md` (agreed with GPT-6.1 Sol review, 2026-12-14)
Headline is now "predicting PRs that will edit the same files" on public STALE artifacts, complete
file-overlap labels, recall@5 primary. The text below is the original draft, kept for history.

## Evaluation (original draft)
Layer 1, no LLM, the headline:
- Data: STALE-bench `instances/django.jsonl`, 417 coupled PR pairs over 205 Django PRs (third-party labels).
- Query: for each PR in a pair, its title + body is "my task". Candidates: every other PR in the 205.
  Positives: PRs STALE lists as coupled with it. The query PR's own diff and files are never used.
- Arms: (1) BM25 over PR text+diff, (2) local dense embeddings (small CPU model), (3) hybrid RRF,
  (4) "git log + grep" heuristic (identifiers in task text grepped against PR diffs), (5) HeadsUp graph,
  (6) matched control: HeadsUp pipeline with the graph walk turned off (seeds only).
- Metrics: recall@5, precision@5, MRR, nDCG@10, tokens per briefing, p50/p95 latency.
  Paired bootstrap 95% CIs over queries, clustered by PR. Per-query wins/losses.
- Leakage: code graph indexed at a commit older than every PR's base commit.
Layer 2, small pilot (if quota allows): STALE real-derived tier (36 instances), blind vs graph briefing,
1 to 2 trials, agent via `codex exec`, graded by running the oracle test after merge. Reported as a pilot.

## Known risks
- STALE "coupled" may mean shared files, which favours lexical file-name matching. We report whatever
  wins, per arm.
- PR bodies are template-heavy (Django PR template). Strip template boilerplate for all arms equally.
- Static call graph misses Django dynamic dispatch (signals, URL routing). State it.
- HydraDB on Docker may not fit the memory budget; SQLite fallback keeps the eval running.

## Order of work
1. Env: venv, `pip install selfgraph[code,mcp]`, Django clone at the chosen commit, index it (SQLite first).
2. PR ingest + Layer 1 baselines (BM25, dense, hybrid, grep).
3. HeadsUp graph arm + control. Run Layer 1. Write results.
4. Switch store to HydraDB, rerun graph arm, confirm parity, add SPpaths "why" paths.
5. MCP server + briefing CLI + demo task.
6. Change Radar UI.
7. Layer 2 pilot.
8. README, results tables, keyless replay, GTM memo, video script, upstream issue/PR draft.
