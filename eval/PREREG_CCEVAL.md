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
