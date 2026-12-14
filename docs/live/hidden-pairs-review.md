# HeadsUp review of 22 hidden PR pairs in hydra-db/selfgraph

I read both diffs for each pair and traced all 37 links at `c727aca62b`. Arrows point from caller to callee. I looked for a change that the other edit relies on and checked the actual hunks when line numbers differed. This was a static review. I did not merge or run the PRs. A file check limited to the source HeadsUp scans would miss all 22 pairs. Comparing every diff path would miss 18. The four exceptions share only tests or docs, listed below.

**Summary** · 0 real risk · 2 worth a look · 20 harmless

| PR a | PR b | Link | Class | Mechanism or reason |
| --- | --- | --- | --- | --- |
| #1602 | #1479 | `unmerge` → `update_entity` / `updateEntity` | harmless | Unmerge restores retired edges and removes fields from the survivor without changing its name, so the new rename rule adds no alias. |
| #1602 | #1427 | `move_relations` → `schedule`<br>`moveRelations` → `schedule` | harmless | Moved relations still pass their properties to the same writer, while #1427 batches preference reads in `scheduled_versions` / `scheduledVersions`. |
| #1593 | #824 | `Insert.apply` → `foldedWarnings` | harmless | The helper still returns the same warnings for explicit facts, and #824 counts operations in the outer wrapper without reading warnings. |
| #1591 | #1546 | `_cypher_notes` → `read_at`<br>`cypherNotes` → `readAt`<br>`checked_cypher` → `SelfGraph.run_cypher` | harmless | The notes still read without a cache to choose between catalog and scan, and clearing the cache in `run_cypher` leaves its result and errors intact. |
| #1591 | #1525 | `inspect` → `read_at` / `readAt` | harmless | Neither inspector passes a cache, so its new decision filter still gets a fresh cutoff and the same `valid` and `known` fields when present. |
| #1591 | #1455 | `buildParser` → `SelfGraph.checkAnswerable` / `SelfGraph.suggestSchema` | harmless | #1455 changes local startup flags while both methods cache schedule reads internally and keep their CLI arguments and results. |
| #1588 | #1574 | `check_citations` / `_covers` / `checkCitations` → `stem` | worth a look | Matching `virus` to `viruses` can tie a whole decimal match when ranking cited entities, changing which term the checker reports missing. |
| #1588 | #1533 | `check_citations` / `_covers` / `checkCitations` / `covers` → `stem` | worth a look | A new word match can offset the point lost for a reversed time in citation ranking, though it cannot satisfy the separate time check. |
| #1583 | #1582 | `read_commits` → `mask_uri`<br>`readCommits` → `maskUri` | harmless | The Git error handler replaces the record marker only after the separate branch that masks a root outside a working tree has raised. |
| #1583 | #1580 | `migrate_graph` → `mask_uri`<br>`migrateGraph` → `maskUri` | harmless | Migration masks an explicit destination URI, while #1580 reads the final port in the default local branch. |
| #1583 | #1362 | `SQLiteStore.__init__` → `mask_uri`<br>`SQLiteStore.constructor` → `maskUri` | harmless | The constructors mask rejected server addresses only for display, and the new lock timeout uses a separate numeric option. |
| #1583 | #824 | `_require_server_uri` → `mask_uri`<br>`falkorAddress` → `maskUri` | harmless | #824 validates a telemetry URL separately and leaves both store address errors that use masking unchanged. |
| #1574 | #1455 | `buildParser` → `checkCitations` | harmless | The citation command checks decimals against evidence read from files without starting a local store. |
| #1574 | #1362 | `buildParser` → `checkCitations` | harmless | The SQLite timeout never reaches the citation command, which still reads `report.ok` after the decimal check. |
| #1546 | #1450 | `build_parser` → `checked_cypher` | harmless | #1450 passes time filters only to relation listing, leaving the Cypher command and its query hints alone. |
| #1545 | #1430 | `listEntities` → `GraphPrimitives.matchNodes` | harmless | #1545 adds adjacent namespace count methods and leaves `matchNodes` and its `id_gt` option intact for cursor paging. |
| #1538 | #1455 | `buildParser` → `SelfGraph.checkAnswerable` | harmless | #1538 can reject excessive depth or terms, but #1455 changes neither input and leaves the CLI default depth at 3. |
| #1533 | #1455 | `buildParser` → `checkCitations` | harmless | The ordered digit check runs on supplied evidence without using the new local startup default. |
| #1533 | #1362 | `buildParser` → `checkCitations` | harmless | The command still uses `report.ok` for its exit status and opens no SQLite connection. |
| #1455 | #1439 | `check_settings` → `as_input` | harmless | The startup flag is parsed separately, and the instructions and prompts passed to `as_input` do not trigger the new `Extraction` error handler. |
| #1439 | #1362 | `check_settings` → `as_input` | harmless | The timeout has its own validator, and neither settings model passed to `as_input` is an `Extraction` subclass. |
| #1439 | #824 | `Insert.apply` → `validateFacts` | harmless | Validation adds entity details but preserves the error code that telemetry counts before rethrowing the error. |

**Why the two citation pairs merit a look.** With only entity citations, the first record wins a tie. For `Viruses 5.3 [1,2]`, try records `virus 3.5` and `5.3`. With #1574 alone the second wins. With #1588 too, the first ties and the missing term changes from `Viruses` to `5.3`. For #1533, substitute `10:30` and `30:10` for the two decimals. The same tie occurs. The sentence still fails both checks, and the coverage helpers still require the correct number. The open question is whether reviewers want that change in the diagnostic.

**Shared paths outside the scan.** #1574/#1362, #1439/#1362 and #1439/#824 share `typescript/test/conformance/py_side.py` and `typescript/test/conformance/ts_side.ts`. #1439/#824 also shares `tests/test_mcp.py`. #1455/#1439 and #1439/#1362 share `docs/errors.md`. The edits cover different cases or sections.
