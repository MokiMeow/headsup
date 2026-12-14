# HeadsUp | Two-minute demo

## Before recording

Open the [README](../README.md) in Markdown preview at the Layer 6 table. Keep the [saved results](../eval/results/layer6_cceval.json) and the [SelfGraph PR report](live/hydra-db-selfgraph.md) handy. Use the table below for the opening shot if the README text is too small.

Use the [prepared Django index and changes](reproduce.md) on [HydraDB](hydradb.md). From the repo root, start `make ui STORE=hydradb`. Open the Change Radar links below in fresh Chrome tabs. Check the HydraDB badge.

In Claude Code, use the `headsup` stdio server running `.venv\Scripts\python.exe -m headsup.mcp_server` from the repo root. Set `HEADSUP_STORE=hydradb` and leave `HEADSUP_CHANGES` unset. Check that `preflight` appears in `/mcp`. Trim startup waits and keep the briefing timer visible.

## 0:00 to 0:15 | Layer 6 results

**Screen** Hold the table for 15 seconds. Highlight the vector and HeadsUp rows together. Keep the sample and model visible.

**CrossCodeEval official Python test set** | Seeded sample of 400 tasks across 211 repos | `gpt-6.1-sol`

| Context | Exact match |
|---|---:|
| None (current file only) | 0.268 |
| Official vector RAG | 0.395 |
| Graph only | 0.4275 |
| **HeadsUp (graph + vector)** | **0.490** |

**HeadsUp vs vector** | +9.5 points (95% CI +5.8 to +13.3) | 50 wins / 12 losses

**Say** "HeadsUp raised exact match from 39.5% to 49.0% with the same model and a matched context budget. The graph alone gained 3.3 points over vector. That wasn't statistically significant."

## 0:15 to 0:35 | What goes into the prompt

**Screen** Show the [frozen design](../eval/PREREG_CCEVAL.md#change-log). Highlight the graph share, then the vector snippets. Show the following captions in sequence.

- Current file excluded from the index. Graph-context construction on SQLite took 4 ms at the median and 13 ms at p95. This excludes loading declarations and vector retrieval.
- Exact McNemar p < 0.0001. Edit similarity +3.6 points (95% CI +2.1 to +5.2).
- The scored run used SQLite. On a seeded subset of 50 test tasks from 47 repositories, HydraDB produced byte-identical `graph_only` and `headsup` contexts on all 50.

**Say** "We froze the design on 100 separate development tasks before any model call. HeadsUp reads the code before the cursor. It spends up to half the budget on definitions from other files and fills the rest with the top vector matches."

## 0:35 to 0:50 | From a definition to a pull request

**Screen** Show the [live SelfGraph snapshot](live/hydra-db-selfgraph.md). Highlight PR #1362 and PR #1439. Point to the authors, then trace `check_settings` to `as_input`. Caption the row with `22 pairs of open PRs linked only by a call, construct or inherit edge with no shared source file`. A manual review of both diffs for all 22 found 0 real risks, 2 worth a look and 20 harmless ([review](live/hidden-pairs-review.md)), so these are leads, not warnings to act on blindly.

**Say** "The same engine can tell me who's changing code I depend on. Here, check settings calls as input. Different files, different authors. I'd read both PRs before assuming anything breaks."

## 0:50 to 1:05 | Change Radar

**Screen** Show [the bulk_create ticket](http://127.0.0.1:8765/#task=Make%20QuerySet.bulk_create%28%29%20return%20primary%20keys%20on%20SQLite%20when%20update_conflicts%20is%20used.). Point to **Why** on PR #18450. Switch to [the admin ticket](http://127.0.0.1:8765/#task=Show%20a%20confirmation%20count%20on%20the%20admin%20delete_selected%20action%20page%20for%20inline%20formsets.). Trace the path on PR #19105.

**Say** "This pre-flight briefing follows the SelfGraph code graph in HydraDB. Here another team edited the method in my ticket. Here a call path explains why the change matters. Django teams are simulated."

## 1:05 to 1:20 | Brief the agent

**Screen** Paste this prompt into Claude Code. Expand the MCP result. Highlight the reason for PR #20183 and the unresolved name `text_preview`.

```text
Call the headsup MCP tool preflight with {"task":"Add a text_preview(html, n) helper in django/utils/html.py, reusing strip_tags.","since":"2025-09-01","max_items":5}. Show the result and stop. Do not edit files.
```

**Say** "My agent gets the same briefing before editing. HeadsUp found a change to the file I named. It couldn't find the new helper. The briefing itself needs no model call."

## 1:20 to 1:50 | STALE overlap and merge tests

**Screen** Open [Benchmarks](http://127.0.0.1:8765/#bench). Point to Layer 1 recall@5 and precision@5. Caption the results with `The original SQLite run had 31.62% recall@5. The corrected run had 30.82% on both SQLite and HydraDB.`. Cut to the saved blind run below. Highlight `return strip_tags(html)[:n]` and the error. Show the Layer 2 pass counts.

```powershell
Get-Content eval/layer2/runs.jsonl | ForEach-Object { ConvertFrom-Json -InputObject $_ } | Where-Object { $_.id -eq 'strip_tags__rename' -and $_.cond -eq 'blind' } | Format-List b_patch,solo_pass,merged_err
```

**Say** "In the original SQLite run on 205 Django PRs, precision rose 8.7 points. Recall, our primary measure, rose 2.7 points. That was inconclusive. In the merge pilot this preview passed alone, then failed after a scripted rename. Without a briefing, none of the 12 tasks passed after merge. Ten passed with vector and nine with HeadsUp. The tickets named the helpers. We can't separate the methods here."

## 1:50 to 2:00 | Where the graph didn't help

**Screen** Show `Layers 4 and 5 | Bug localization | SWE-bench Lite Django and SelfGraph issues`. Add `Django issue alone finds the right file 93.9% of the time`. Final runs are in progress. [L4/L5 final]

**Say** "The graph didn't beat vector at locating bugs. The Django issues mostly name the file already. The gain we measured was in cross-file completion."

Stop the UI with Ctrl+C after recording.
