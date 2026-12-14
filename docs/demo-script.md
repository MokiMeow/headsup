# Two-minute demo script

1. **0:00 The problem (15 s).** "Two teams, one codebase, both using agents. Team A renames a helper in
   an open PR. Team B's agent uses the old name. Both PRs pass. The merge breaks." Show the Layer 2
   blind run: the merged test fails with `NameError: name 'phone2numeric' is not defined`.
2. **0:15 HeadsUp in Claude Code (35 s).** Paste a ticket. The hook adds the pre-flight briefing before
   the agent starts: the rename PR, its team, and why it reaches the task. The agent writes code that
   works after the rename lands.
3. **0:50 Change Radar (30 s).** Open the UI. Run "Make QuerySet.bulk_create() return primary keys on
   SQLite when update_conflicts is used." Four real Django PRs that edit `bulk_create`, the reason for
   each, 1.5 seconds, no LLM. Show the store badge: HydraDB.
4. **1:20 The numbers (30 s).** Benchmarks tab. Layer 1: precision@5 up 8.7 points over hybrid vector
   search (significant); recall@5 not significant, said on screen. Layer 2 table.
5. **1:50 Close (10 s).** "SelfGraph code graph on HydraDB, MCP tool, hook, one command to run."
