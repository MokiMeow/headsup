# Layer 6 protocol: CrossCodeEval (official test set), graph context vs the official vector RAG context

Committed before any Layer 6 retrieval code exists and before any LLM call on this benchmark.

## Why this benchmark
CrossCodeEval (Ding et al., NeurIPS 2023 Datasets and Benchmarks; Apache-2.0; github.com/amazon-science/cceval)
asks a model to finish one line of code that depends on definitions in other files of the same repository.
It ships official retrieval contexts. We use its **Python line-completion test set** (2,665 tasks, 471 repos).
Its repositories are small 2023 GitHub projects, so they are far less memorized than Django.

## Instances
- Order: all 2,665 task_ids shuffled with `random.Random(42)`.
- A repository is usable if `owner/repo` can be resolved on GitHub and its commit (the hash suffix of the
  `repository` field) can be checked out. Usability is decided by cloning only, before any scoring.
- **Test sample:** the first 400 shuffled tasks whose repository is usable.
- **Dev:** the next 100 usable tasks. Graph-context design and any debugging use dev only, and only the
  retrieval proxy below (no LLM call on dev or test before the design is frozen).
- The task lists are committed (`data/cceval/test400.json`, `data/cceval/dev100.json`) before the first
  test LLM call.

## Arms (same LLM, same prompt, same in-file prompt)
- `none`: the official in-file prompt only (`line_completion.jsonl`).
- `vector`: the official `rg1_openai_cosine_sim` cross-file context, used as released (vector RAG with
  OpenAI embeddings, chosen by the benchmark authors).
- `headsup`: cross-file context built from the SelfGraph code graph of the repository (indexed with
  `code.index`, current file excluded from the index), limited per task to the same o200k token count as that
  task's official vector context.
The current file is never in any cross-file context.

## Model and prompt
gpt-6.1-sol at low effort via `codex exec`, with the same isolation flags as Layers 4 and 5. Prompt: the
cross-file context block, then the in-file prompt, then "Write only the code that completes the current
line." Output schema `{"completion": string}`. One retry on error; errors count as wrong.

## Metrics (official definitions)
First non-empty line of the completion, compared with the ground truth after stripping whitespace:
exact match (EM, primary), edit similarity (ES, `rapidfuzz.fuzz.ratio`) and identifier exact match.
Primary test: EM, `headsup` vs `vector`, paired bootstrap (10,000 resamples, seed 42), success = 95% CI above
zero, plus exact McNemar. Secondary: ES; `vector` vs `none` and `headsup` vs `none`. Cost: tokens and seconds
per question, and retrieval time.

## Retrieval proxy used on dev
Whether the ground-truth line's identifiers (names other than Python keywords and builtins) appear in the
cross-file context. Used only to design the graph context on dev.

Results are reported whatever they show. No task is dropped after scoring.

## Change log
- 2026-12-14 21:03 IST (commit 5484ba7; an earlier draft of this entry said 22:05, which was wrong), **design frozen on dev100, before any test context or any LLM call**:
  - Dev fixes to the graph context (general, not per task): render a module outline when the cursor follows a
    module; use the prompt's known type for `self.x.`; never exceed the token budget.
  - Dev retrieval proxy (mean share of ground-truth identifiers present): official vector 0.441, graph only
    0.377, graph + vector 0.544 (better than vector on 27 dev tasks, worse on 9). Shares tried on dev:
    0.25 0.521, 0.33 0.531, 0.5 0.544, 0.67 0.542; 0.5 chosen as the best.
  - **Arms are now:** `headsup` (primary) = graph definitions take up to 50% of the per-task budget and the
    official vector chunks fill the rest in their released order (same total o200k budget as `vector`);
    `graph_only` (secondary) = graph definitions alone at the full budget; `vector`; `none`.
  - Primary test unchanged: EM, `headsup` vs `vector`, paired bootstrap and exact McNemar.
  - Because `headsup` reuses the vector arm's top chunks, the comparison measures whether graph-chosen
    definitions are worth more than the vector retriever's lowest-ranked half of the budget.
- After the scored run (see git log for the exact time), **sensitivity analyses added to the report (not the primary
  test)**: official-style comment removal before exact match; and the 272 test tasks whose repository never
  appears in dev100 (52 repositories are shared between dev and test, because tasks were sampled, not repos).
  Clarification: the HeadsUp context is capped at the vector context's token count; it is equal on 100 of 400
  tasks and smaller on the rest (packing stops at the last whole line that fits).
- **Post-hoc ablation declared before it is run** (commit cd98cc6) (requested by an independent review):
  arm `headsup_noedges` = the frozen HeadsUp context with the one graph-traversal step (base classes reached
  through `EXTENDS` edges) turned off; symbol resolution through the graph's entity index is unchanged. Same
  400 tasks, model and prompt. Reported as an ablation, not as a new primary test.
- Ablation result (commit 0aeeafd): `headsup_noedges` 0.492 vs `headsup` 0.490 EM (diff -0.3, CI -2.5 to
  +2.0, W/L 9/10); only 27 of 400 contexts differ. Reported as is.
- Note: three entries above first carried wrong clock times; they now cite commits. Git commit times are the record.
