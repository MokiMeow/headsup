# HeadsUp | Two-minute demo

## Before recording

Use the [prepared Django index and ingested changes](reproduce.md) on [HydraDB](hydradb.md). From the repo root, start `make ui STORE=hydradb`. In Claude Code, use the `headsup` stdio server running `.venv\Scripts\python.exe -m headsup.mcp_server` from the same directory. Set `HEADSUP_STORE=hydradb` and leave `HEADSUP_CHANGES` unset. Check that `preflight` appears in `/mcp`.

Open each Change Radar link in a fresh Chrome tab. The page reads the hash on load. Verify the HydraDB badge. Have the [SelfGraph report](live/hydra-db-selfgraph.md) open in Markdown preview. Trim waits for startup and Claude Code's reply. Keep the actual briefing timer visible.

## 0:00 to 0:15 | The failing call

**Screen** In PowerShell, show the saved blind run. Highlight `return strip_tags(html)[:n]`, then the error.

```powershell
Get-Content eval/layer2/runs.jsonl | ForEach-Object { ConvertFrom-Json -InputObject $_ } | Where-Object { $_.id -eq 'strip_tags__rename' -and $_.cond -eq 'blind' } | Format-List b_patch,solo_pass,merged_err
```

**Say** "This text preview passed its test. Then I merged a scripted rename from our Django pilot. The old helper vanished. Git accepted the patch, but Python couldn't run it."

## 0:15 to 0:35 | Start from the ticket

**Screen** Run the command. Highlight PR #20183, the file explanation and the unresolved name `text_preview`.

```powershell
.venv\Scripts\python.exe -m headsup.cli brief "Add a text_preview(html, n) helper in django/utils/html.py, reusing strip_tags." --since 2025-09-01 --store hydradb
```

**Say** "Here's the same task against historical Django PRs. This change edits the file I named. HeadsUp also tells me it couldn't find the new helper. The teams are simulated, and the dates come from base commits."

## 0:35 to 0:50 | Change Radar

**Screen** Show [the bulk_create ticket](http://127.0.0.1:8765/#task=Make%20QuerySet.bulk_create%28%29%20return%20primary%20keys%20on%20SQLite%20when%20update_conflicts%20is%20used.). Point to **Why** on PR #18450. Switch to [the admin ticket](http://127.0.0.1:8765/#task=Show%20a%20confirmation%20count%20on%20the%20admin%20delete_selected%20action%20page%20for%20inline%20formsets.). Trace the path on PR #19105.

**Say** "Here the PR edits the exact method in my ticket. On this admin task, I can follow a path through the code instead. SelfGraph gets those relationships from the graph on HydraDB."

## 0:50 to 1:05 | Claude Code

**Screen** Paste this prompt into Claude Code. Expand the MCP tool result and select the `why it reaches your task` line.

```text
Call the headsup MCP tool preflight with {"task":"Add a text_preview(html, n) helper in django/utils/html.py, reusing strip_tags.","since":"2025-09-01","max_items":5}. Show the result and stop. Do not edit files.
```

**Say** "I can give my agent the same information before it edits anything. The read-only tool builds the briefing without a model call. With the graph loaded, that takes about one to four seconds."

## 1:05 to 1:20 | Real open PRs

**Screen** Switch to `docs/live/hydra-db-selfgraph.md`. Show the snapshot revision and highlight the first row, #1439 and #1362. Point to both authors and the function names.

**Say** "On SelfGraph itself, these authors changed different files. Check settings calls as input. Six pairs had a connection across files like this. I'd read the other PR before assuming anything breaks."

## 1:20 to 1:50 | Results

**Screen** Open [Benchmarks](http://127.0.0.1:8765/#bench). Compare **Hybrid vector search** and **HeadsUp** under **Recall@5**, then **Precision@5**. Point at the confidence interval. Scroll to Layer 2 and trace **Passes after merge** down the column.

**Say** "Across 205 Django PRs, our primary measure was recall. It rose 2.7 points, but the interval crosses zero. Precision rose 8.7 points. Turning off the graph walk preserved that gain. In the 12-task rename pilot, no blind run passed after merge. Ten passed with vector search and nine with HeadsUp. The tickets named the helpers. Either briefing helped here."

## 1:50 to 2:00 | Close

**Screen** Return to the highlighted SelfGraph row. Overlay `make eval` and `docs/reproduce.md`. Stop the UI with Ctrl+C after recording.

**Say** "I'd start by reading PR 1439. To check the evidence yourself, run make eval after setup. It flags incomplete results."
