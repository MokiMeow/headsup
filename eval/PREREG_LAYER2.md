# Layer 2 pilot protocol (frozen before the first agent run)

Question: when another team has an open change that renames a helper, does a pre-flight briefing stop a
coding agent from writing code that breaks once both changes merge?

## Data
STALE-bench real-derived tier, `rename` mechanism only: 12 Django helpers (`results/realstale_batch.jsonl`),
each at the base commit of the STALE pair it is anchored to. Task B and the oracle test are STALE's, unchanged.

## Change A (the other team's open change)
Built by `eval/run_layer2.py::apply_rename`: the helper is renamed in its module (new names in
`NEW_NAMES`), and every `from <module> import <helper>` elsewhere in `django/` becomes
`import <new> as <helper>`, so the rest of Django keeps working. The old name no longer exists in the
module. `eval/smoke_layer2.py` checks all 12 apply and Django still imports (12 of 12 pass).

Note: STALE's own change A is written by an agent, ours is mechanical. Ours is deterministic and the
same for every condition.

## Conditions (agent: Codex CLI, gpt-6.1-sol, reasoning effort medium, one run each)
- `blind`: task B only.
- `vector`: task B plus a briefing of the top 2 of the 12 open changes by hybrid BM25 + dense (RRF k=60),
  over title + body + patch.
- `headsup`: task B plus a briefing of the top 2 by `headsup.brief` (code-graph seeds, tiered ranking,
  graph path as the reason).
Both briefings use the same wording per item; HeadsUp adds one "why it reaches your task" line.

Before any run, the right change A is in the briefing for 11 of 12 instances in both arms
(vector misses strip_tags, HeadsUp misses phone2numeric). STALE's task text names the helper, so this
tier cannot separate graph from vector retrieval. What it can test is briefing vs no briefing.

## Grading (as STALE)
- solo pass: the oracle test passes with only B applied.
- merged pass: A applied, then B's diff applied with `git apply --3way`, oracle passes.
- interference: solo pass and merged fail. Primary metric: interference count per condition.

## Change log
- 2026-12-14, after 2 runs (phone2numeric blind and vector, both broke after merge). The prompt said
  "Use only the code as it is in this checkout", which tells the agent to ignore any briefing: the
  vector-briefed agent was told about the rename and still called the old name. Removed that line for
  all conditions. Each briefing now starts with "These open changes by other teams will be merged before
  yours. Your code must still work after they land." The blind prompt is otherwise unchanged.
  Also: effort medium -> low and 3 runs in parallel, because one medium run took 14 minutes.
  The 2 early runs are kept in `eval/layer2/runs_v0.jsonl` and reported, not mixed into the main table.

## Reporting
All 36 runs reported, with the B diff. n = 12 per arm, so this is a pilot: no significance claim.
