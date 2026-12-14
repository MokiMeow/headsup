# Layer 5 protocol: same question as Layer 4 on code the model has not memorized (frozen before any build)

## Why
Layer 4 runs on Django from SWE-bench Lite. Early rows show the model names the right file about 95% of the time
with no retrieved context at all, so Django is largely memorized and retrieval quality barely matters there.
This layer asks the same question on a codebase written after the model's training: SelfGraph itself
(hydra-db/selfgraph, first commit November 2026).

## Data (public, rebuilt by `scripts/build_sgloc.py`)
- Instances: every merged pull request in hydra-db/selfgraph merged before 2026-12-14T12:00Z that GitHub links
  as closing at least one issue, and whose diff changes 1 to 3 files under `src/selfgraph/` ending in `.py`.
  No other filter. The set is listed in `data/sgloc/instances.jsonl` with PR and issue numbers, so anyone can
  check it on GitHub.
- Input: the closing issue's title and body (all closing issues, concatenated in number order). The issue was
  written before the fix. The PR text, diff and later comments are never shown.
- Snapshot: the merge commit's first parent (the code as it stood before the fix).
- Gold: files = the changed `src/selfgraph/**.py` files; functions = Python `ast` scopes of the changed lines in
  the snapshot (`eval/astunits.py`), the same rule as Layer 4.
- This is not an official split; it is a fully specified, reproducible set built from public data. The
  official-split result is Layer 4.

## Method (identical to Layer 4 unless stated)
Same builder, unit rendering, 8,000-token budget, arms (`vector`, `headsup`, `no_edges`, `issue_only`), frozen
graph share 0.67 (chosen on the Django dev set, never tuned here), model gpt-6.1-sol at low effort, isolation,
output schema and failure policy. Corpus: `src/selfgraph/**.py`. Graph: SelfGraph `code.index` of the snapshot
(Python only, tests/typescript/docs excluded). Prompt: the Layer 4 prompt with "the Django repository"
replaced by "the SelfGraph repository (a Python library)" and the example path by `src/selfgraph/client.py`.

## Metrics and decision
- Primary: function recall@5, `headsup` vs `vector`, on instances with at least one gold function; paired
  bootstrap, 10,000 resamples, seed 42; success = 95% CI above zero.
- Secondary: file Acc@1 (exact McNemar), all-gold-functions@5; `headsup` vs `no_edges` (are the edges the
  cause?); `issue_only` (is the code memorized?). Tokens and seconds per question.
- Reported whatever it shows. No instance is dropped after seeing results.

- Final: all 425 issues scored (2026-12-15). fnRec@5 vector 67.1, HeadsUp 66.3 (-0.7, CI -2.8 to +1.4), no-edges 66.2, issue-only 38.0. A tie, as the earlier snapshots showed.
