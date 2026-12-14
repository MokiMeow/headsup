# HeadsUp v2 protocol: design on dev, score once on held-out (committed before any v2 design work)

Layers 4 and 5 score the frozen v1 method; their results are the record and are reported unchanged.
v2 is a new version of the graph context, developed the way a method should be:

- Split (`data/sgloc/v2_split.json`): the 425 Layer 5 instances sorted by merge time; the first 212 (merged up
  to 2026-12-05) are **dev**, the last 213 are **held out**.
- v2 is designed using dev instances only: context-presence statistics and, if needed, LLM runs on dev.
  No v2 design decision looks at a held-out instance, its v1 results or its gold.
- Before scoring, the v2 code and every parameter are committed, with a change log entry naming the commit.
- Held-out scoring is run once: arms `vector` (unchanged) and `headsup_v2`, same model (gpt-6.1-sol, low),
  prompt, schema, isolation, budget (8,000 tokens) and failure policy as Layer 5.
- Primary: function recall@5, `headsup_v2` vs `vector`, held-out instances with a gold function, paired
  bootstrap (10,000, seed 42), success = 95% CI above zero. Secondary: file Acc@1 with exact McNemar.
- Also reported: v2 on Django Lite (post hoc, labelled as such, since Lite v1 results were seen first).
- Reported whatever it shows.

## Change log
