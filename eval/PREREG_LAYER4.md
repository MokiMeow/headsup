# Layer 4 protocol: same LLM, vector RAG vs graph RAG, SWE-bench Lite (frozen before any Lite inference)

Design reviewed by GPT-6.1 (high effort, read-only) on 2026-12-14; its verdict was GO WITH CHANGES and all five
top changes are adopted (independent gold, stronger vector baseline with equal skeletons, a no-edges control,
enforced prompt-only inference with real token budgets, HydraDB run and replayable outputs).

## Question
Given a GitHub issue and 8,000 tokens of retrieved code context, does the same LLM localize the fix better when
the context is chosen by the SelfGraph code graph than when it is chosen by vector retrieval?

## Data
- Test: SWE-bench Lite, official `test` split, all 114 `django/django` instances. Input is `problem_statement` only.
- Dev: a custom development subset drawn from full SWE-bench `test`, django, disjoint from Lite, single-file
  patches, every k-th by instance id (40 instances). Not an official split.
- Disclosure: Layer 3 (no LLM, file-level retrieval) ran on 28 Lite instances before this protocol was written.

## Gold (independent of SelfGraph)
Changed lines of the gold patch (removed lines, and the line before each insertion) are mapped to the innermost
`def` scope by Python's `ast` on the base-commit file (`eval/astunits.py: scope_at`), else the class body, else
`<module>`. Gold functions = scopes of kind function. Function-eligible instances have at least one.

## Code units and rendering (identical for every arm)
`eval/astunits.py`: each function/method is one unit (split into 80-line parts above 120 lines), class headers and
module-level blocks are units; skeletons list every def/class line of a file (max 40). Budgets are counted with
tiktoken `o200k_base`. 8,000 tokens per context.

## Arms
- `vector`: skeletons of its top 3 files, then units in hybrid order (BM25 + bge-small, RRF k=60, over all units).
- `headsup`: skeletons of anchor files; anchors in order: traceback frames in the issue, names in the issue
  resolved in the graph, SelfGraph entity-search hits (max 10); each anchor's unit with its typed 1-hop edges
  (`A calls B (path:line)`, CALLS/CONSTRUCTS/EXTENDS both ways, max 12 shown); 1-hop neighbour units ranked
  cross-file first, then BM25 relevance to the issue; all of that capped at a graph share of the budget; then
  the vector order fills the rest without repeats.
- `no_edges`: identical to `headsup` with no edges and no neighbour units (attribution control).
- `issue_only`: the issue and no context (diagnostic of what the model already knows).

Graph share: chosen from {0.33, 0.5, 0.67} on dev only, as the share with the highest mean rate of gold
functions present in the `headsup` context (no LLM involved); ties go to 0.5. `no_edges` uses the same share.

## Inference
gpt-6.1-sol via `codex exec`, reasoning effort low, fresh ephemeral session per call, empty working directory,
read-only sandbox, user config and rules ignored, all tool features disabled, JSON output schema. Prompt in
`eval/run_layer4.py`. Arm order rotates per instance. Any tool item in the event stream marks the call
contaminated (reported, scored as is). A process error gets one retry; timeouts and invalid JSON score as misses.

## Metrics and decision
- **Primary:** function recall@5 (strict: path and qualified name), `headsup` vs `vector`, on the
  function-eligible Lite instances. Paired bootstrap, 10,000 resamples, seed 42. Success = 95% CI above zero.
- Secondary: file Acc@1 over all 114 (with exact McNemar), all-gold-functions@5, any-gold-function@5.
- Attribution: `headsup` vs `no_edges` (is it the edges?), `no_edges` vs `vector`.
- Diagnostics: gold present in each context before inference; `vector` vs `issue_only`; strata (gold function
  named in the issue, reached by an edge, unreachable) used to explain, not to pick a headline.
- Usage per question: input, cached input, output and reasoning tokens from the event stream; latency of
  retrieval (index update separate) and of the LLM call. Runs use a ChatGPT subscription, so there is no
  per-question charge to report; no dollar figure is invented.

## Store
Contexts are built on SQLite for speed, then the graph arms are rebuilt on HydraDB and compared byte for byte.

## Change log (all before any Lite inference)
- 2026-12-14 18:40 IST: unit embeddings are precomputed on the GPU (`eval/gpu_embed.py`, same model and
  fastembed version, onnxruntime CUDA) into the cache the builder reads, because CPU embedding ran at about
  8 units/s. Checked on 33 units of `django/utils/text.py`: minimum cosine to the CPU vectors 0.9999974.
  Units embedded before this change came from the CPU; both are in the cache and either is used as found.
- The dev build was cut short to keep memory under the laptop's limit; it is rerun from the cache, and the
  graph share is chosen on whatever dev instances finish, with the count reported.
- 2026-12-14 19:30 IST: **declared second-model replication**, before any Lite inference with either model.
  gpt-6.3-astra at reasoning effort high reads the same frozen contexts for the `vector` and `headsup` arms,
  same prompt, schema, isolation and failure policy. Its result is reported next to the primary, whatever
  it shows. The primary model, metric and decision rule above do not change.

- 2026-12-14 19:40 IST: dev stopped at 20 of 40 instances (time). Rule applied by eval/choose_share.py: gold-function presence vector 0.758, headsup 0.767 / 0.783 / 0.808 at shares 0.33 / 0.5 / 0.67. **Frozen share: 0.67.**

- 2026-12-14 19:45 IST: bug fixes from an independent read-only review (gpt-6.3-astra), before any Lite
  inference: edges keep their real type and direction (an inheritance edge was printed as "calls"); every
  graph entity used for an anchor, edge or neighbour must exist at the same line with the same name in the
  checked-out snapshot (the graph is updated in place across commits that move backward in time); anchor order
  is deterministic; traceback frames carry their entity so they get edges; in-memory caches are keyed by
  (path, blob); context info records anchors, edges and neighbours actually included. Lite builds only the
  frozen share. Runner: nonzero exits never count, outputs are schema-checked independently, retries keep both
  attempts, missing runs score as misses, duplicates are counted and ignored, paths match strictly, medians are
  true medians. All Lite contexts were rebuilt after these fixes; none had been sent to a model.
- Gold disclosure: nested functions are labelled by their outermost function and inserted lines belong to the
  scope of the line before them (both arms are graded the same way); 102 of 114 Lite instances have a gold
  function. The Layer 3 diagnostic had 29 Lite instances saved before this protocol, not 28.
