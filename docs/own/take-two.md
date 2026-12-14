# HeadsUp on take-two (from git history, read-only)

Code at `df103c5e1e`: 69 source files, 647 declarations, indexed in 8.4 s on sqlite. 20 commits since 2026-10-01 edit indexed code (0 from unmerged branches), by 1 author(s).

Commit diffs are mapped onto the current HEAD, so an old commit can map imprecisely. A listed change means "read this first", not a proven conflict.

## Task: Change how a report is resolved when it is recorded, in the ledger and checker

5 change(s) reach this task. Briefed in 0.542 s, no LLM.

- `d1a99822` Crew answer through Switch; every changed duty is confirmed (mohith, 2026-11-04, merged): `main.recorded` -> `main.state` -> `main`
- `7d3e2c47` Coordinator fix round: worker replies, render props, initial plan, recovery (mohith, 2026-11-04, merged): `CheckResult` -> `check_manifest`
- `57db0a53` Reports resolve when recorded; human card wording; deterministic deadline tests (mohith, 2026-11-04, merged): `main.recorded` -> `main.state` -> `main`
- `b3de280d` A shoot day where four things go wrong (mohith, 2026-11-04, merged): `CheckResult` -> `check_manifest`
- `0a966b9e` Live state reads like a production office (mohith, 2026-11-04, merged): `Ledger` -> `main` -> `initial_state`

## Task: Add a new duty type and make the dispatcher send it to crew

5 change(s) reach this task. Briefed in 0.273 s, no LLM.

- `7d3e2c47` Coordinator fix round: worker replies, render props, initial plan, recovery (mohith, 2026-11-04, merged): `edits coordinator/config.py, which holds code your task maps to`
- `0a966b9e` Live state reads like a production office (mohith, 2026-11-04, merged): `nameOf` -> `marks`
- `97fe1694` UI: live-data hardening, set model detail and entrance, phone layout (mohith, 2026-11-04, merged): `nameOf` -> `changeSentence`
- `d1a99822` Crew answer through Switch; every changed duty is confirmed (mohith, 2026-11-04, merged): `edits coordinator/dispatcher.py, which holds code your task maps to`
- `804ce27b` Control Room: Switch map, hero set models, release rooms, re-plan card; Discord day room in the demo day (mohith, 2026-11-06, merged): `nameOf` -> `changeSentence`

## Task: Change recovery when a worker reply times out

5 change(s) reach this task. Briefed in 0.362 s, no LLM.

- `d1a99822` Crew answer through Switch; every changed duty is confirmed (mohith, 2026-11-04, merged): `your task names worker, and this change edits it`
- `0a966b9e` Live state reads like a production office (mohith, 2026-11-04, merged): `your task names worker, and this change edits it`
- `7d3e2c47` Coordinator fix round: worker replies, render props, initial plan, recovery (mohith, 2026-11-04, merged): `Loop.handle_worker_reply matches your task text, and this change edits it`
- `b3de280d` A shoot day where four things go wrong (mohith, 2026-11-04, merged): `call_times matches your task text, and this change edits it`
- `57db0a53` Reports resolve when recorded; human card wording; deterministic deadline tests (mohith, 2026-11-04, merged): `worker` -> `main`
