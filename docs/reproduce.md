# Reproducing HeadsUp

Run from the repo root with Git and Python 3.12 on PATH. Use a full Git checkout of HeadsUp so the history checks can see the first commits. No virtual environment activation is needed.

## Replay the saved runs

With GNU Make, run

```sh
make setup
make eval
make verify
```

Setup installs `rapidfuzz` for edit similarity. In Windows PowerShell 5.1, run each equivalent command separately.

```powershell
.\eval.ps1 -Target setup
.\eval.ps1 -Target eval
.\eval.ps1 -Target verify
```

Plain `make` and `.\eval.ps1` both mean `eval`. Setup includes `data`. Replay needs neither an index nor a model login. Use `-Python C:\path\to\python.exe` or `make setup PYTHON=python3` to select the bootstrap interpreter.

| Make | PowerShell | Time estimate | Network and output |
|---|---|---|---|
| `make data` | `.\eval.ps1 -Target data` | 5 to 30 min cold, seconds cached | GitHub and Hugging Face on first use. Checks checkout revisions, parquet files, CrossCodeEval inputs and task lists. |
| `make setup` | `.\eval.ps1 -Target setup` | Data time plus 2 to 10 min | Fetches data first, creates `.venv` and prints pip's install log. Needs a package index or cached wheels. |
| `make index` | `.\eval.ps1 -Target index` | About 2 min for the SQLite code index, plus several minutes for ingestion | Prints file counts and elapsed time, then change and relation counts. Local after fetching data. |
| `make eval` | `.\eval.ps1 -Target eval` | Several minutes with cached Git objects, longer on a cold clone | Replays saved runs through Layer 6. Git may fetch missing blobs. See the gold fallback below. |
| `make layer5` | `.\eval.ps1 -Target layer5` | Seconds with cached labels | Replays only the SelfGraph report in a temporary directory. |
| `make layer6` | `.\eval.ps1 -Target layer6` | Seconds with a cached tokenizer | Replays the five CrossCodeEval arms in a temporary directory. |
| `make verify` | `.\eval.ps1 -Target verify` | Seconds | Offline, standard library and Git only. Reports coverage, integrity failures and unverified commit order. |
| `make eval-fresh` | `.\eval.ps1 -Target eval-fresh` | Hours, potentially overnight | **Calls the Codex CLI with a ChatGPT login.** Needs network for inference, missing Git objects, embeddings and tokenization files. Prints progress, grades and the summary. |
| `make eval-fresh-l6` | `.\eval.ps1 -Target eval-fresh-l6` | Allow hours | **Calls the Codex CLI for 2,000 calls across five arms including the ablation before retries.** Builds test contexts and prints the Layer 6 report. |
| `make live` | `.\eval.ps1 -Target live` | About 1 to 5 min | Requires GitHub access and authenticated `gh`. Prints current SelfGraph PR overlap counts and updates `docs/live/hydra-db-selfgraph.{md,json}`. |
| `make ui` | `.\eval.ps1 -Target ui` | Seconds to start, runs until Ctrl+C | After indexing, starts `python -m headsup.web` and prints `http://127.0.0.1:8765`. Local by default. |

Only `eval-fresh` and `eval-fresh-l6` invoke an LLM. Times are estimates for a laptop. Cold downloads, disk speed and model availability can dominate. The live command refreshes its disposable checkout at `vendor/live-selfgraph`. It reads GitHub without posting. The saved scan missed some pairs editing different functions in one file. Its total is incomplete.

## Inputs

`eval/manifest.json` pins SelfGraph, STALE-bench, HydraDB and the Django snapshot in `vendor/django-snap`. The separate `vendor/django` clone retains history for per-task base commits. It uses Git's blob filter, so later worktree creation can need network access. Setup installs the pinned local SelfGraph with the `code,mcp` extras, plus `rank_bm25 fastembed numpy tiktoken pyarrow asgiref sqlparse`. The last two are needed by Django's oracle tests. Pip dependencies are not locked.

The fetcher downloads the official test shards at the manifest revisions and checks SHA-256 even on cache hits.

| Hugging Face dataset | Local file |
|---|---|
| `princeton-nlp/SWE-bench_Lite` | `data/swebench/data/test-00000-of-00001.parquet` |
| `princeton-nlp/SWE-bench` | `data/swebench_full/data/test-00000-of-00001.parquet` |

The full test split supplies the disjoint development pool. Extra `test-*.parquet` files under `data/swebench_full` would change that pool, so data rejects them. For a checksum mismatch, move the affected file aside and rerun `data`.

### CrossCodeEval

`data` clones [CrossCodeEval](https://github.com/amazon-science/cceval) at `40c68d2b7ca2a8eae95d901ac80e6a540a84a53d` into `data/cceval/src`. It checks the archive before extracting `src/data/crosscodeeval_data.tar.xz` under `data/cceval`, including `python/` and `LICENSES/`. The SHA-256 pins in `scripts/fetch_data.py` cover both `python/line_completion.jsonl` and `python/line_completion_rg1_openai_cosine_sim.jsonl`, including cache hits.

The driver runs `python scripts/fetch_cceval.py` in a temporary copy using the committed `repo_status.json`. This preserves the original repository availability decisions. It compares both generated lists and the working copies with `git show HEAD:data/cceval/test400.json` and `git show HEAD:data/cceval/dev100.json` in order. A mismatch stops setup and leaves the tracked lists intact. Only a fresh run needs the individual task repositories.

The first Layer 6 report can download the `o200k_base` tokenizer if it is missing from the local cache.

## What counts as a replay

The shared driver in `scripts/fetch_data.py` prints the run directory. It copies the runners and required artifacts to `data/replay-*/eval`. The runners can rewrite grades and summary JSON there without changing the published logs. The final table shows each metric's denominator. Lower interference is better in Layer 2.

1. **Layer 1** reads the original SQLite results for 205 queries (31.62% HeadsUp recall@5), then the corrected SQLite and HydraDB results (30.82% on both). The report includes all arms, paired intervals, seed counts and the number of differing HeadsUp records. Secondary intervals use the runner's paired bootstrap on matching query IDs.
2. **Layer 2** runs `run_layer2.py regrade` then `report`. It applies the 36 saved patches in disposable Django worktrees and executes the solo and merged oracle tests. The two earlier prompt trials are reported separately. Replay executes code from the patches, so use a trusted checkout.
3. **Layer 3** runs `run_swebench.py report --store sqlite` on saved ranks. A partial diagnostic reports how many of the 114 issues it covers.
4. **Layer 4** runs `run_layer4.py report --split lite --store sqlite` and repeats it with `--replication`. The primary has four arms and the replication has only `vector` and `headsup`. File accuracy uses all 114 issues. Function recall uses the 102 eligible issues. A missing or incomplete model log gets no score.
5. **Layer 5** runs `run_layer4.py report --split sgloc` on a copy of `eval/layer4/runs_sgloc_sqlite.jsonl`. The frozen roster has 425 issues and four arms. A partial replay stages labels only for issues with at least one logged attempt. The grader counts missing answers for reported arms on those issues as misses. The partial score describes that sample only.
6. **Layer 6** runs `python eval/run_cceval.py report` on a copy of `eval/layer6/runs_test.jsonl`. It scores `vector`, `headsup`, `none`, `graph_only` and `headsup_noedges` on the same 400 tasks. The full replay writes `eval/results/layer6_cceval.json` inside the printed run directory. The standalone `layer6` target prints the report and discards the copy.

The Layer 4 gold folders are ignored by Git. If labels are absent and a complete run log is available, replay reads only the patched files at their base commits and uses the context builder's AST grading functions. It skips retrieval and context building. On a clean clone it caches labels under `data/gold_lite_sqlite`. The first import can download the tiktoken encoding. Neither parquet nor a context build can recover missing model answers.

Layer 5 uses cached labels from `eval/layer4/gold_sgloc_sqlite`. Replay can reconstruct missing labels for logged issues from `data/sgloc/instances.jsonl` and the SelfGraph Git history in `vendor/selfgraph-src` or `vendor/selfgraph`. It never requests new answers. Use `python scripts/cost_table.py` to update the [cost and latency snapshot](cost.md) from saved measurements.

`verify` allows partial coverage for Layers 1 to 5. Logged failures count as attempts. Duplicate IDs within an arm, unexpected arms and incorrect recorded models or effort fail verification. The Lite roster hash is checked once all 114 distinct IDs are present. Layer 2 records effort but omits the model name.

Layer 6 requires exactly one row for every frozen test task in each of the five arms, all with `gpt-6.1-sol` at low effort. The first commit of `eval/PREREG_CCEVAL.md` must be a strict ancestor of the first commit of `eval/layer6/runs_test.jsonl`. Both commits are required. Earlier layers print `SKIP` for an uncommitted result. Shallow history, a missing protocol or a failed check returns a nonzero exit status.

## Fresh runs and store selection

### Layers 1 to 4

After setup, run one sequence. **Allow hours and check your ChatGPT usage limits first.** The Codex CLI must be on PATH with access to both models.

```powershell
codex login
.\eval.ps1 -Target index
.\eval.ps1 -Target eval-fresh -Shards 2
```

```sh
codex login
make index
make eval-fresh SHARDS=2
```

Each invocation starts in a new `data/fresh-*` directory so the runners cannot skip calls based on published JSONL files. It reruns the current Layer 1 code and Layer 3 retrieval. It then builds Lite contexts in sequential shards (`--shard 0/2`, then `--shard 1/2` by default) using the share frozen in `eval/layer4/share.json`. The protocol stopped dev at 20 of 40 and chose 0.67. Repeating the choice on a different subset would change the experiment.

Layer 4 schedules 456 primary calls (gpt-6.1-sol, low) and 228 replication calls (gpt-6.3-astra, high) on those same contexts, before retries. Layer 2 runs `prepare`, then `run` for 36 more calls (gpt-6.1-sol, low). The runners report fresh results at the end. Model outputs and timings can vary. The original Layer 1 code predates a case-matching fix, so use replay for that score of record. Fresh runs retain their scratch worktrees and generated files under the printed directory. Avoid concurrent runs against the same graph store.

SQLite is the default. For HydraDB, first follow [the local node instructions](hydradb.md), then use `make index STORE=hydradb` or `.\eval.ps1 -Target index -Store hydradb`. Pass the same store option to `ui`, `live` or `eval-fresh` as needed. The saved SWE-bench runs use SQLite regardless of store selection. Replay shows both stores for Layer 1.

### Layer 6

After setup, sign in to the Codex CLI with access to `gpt-6.1-sol`. Run `make eval-fresh-l6` or `.\eval.ps1 -Target eval-fresh-l6`. This target uses SQLite and builds its own index. It starts with empty context and result directories under `data/fresh-l6-*`. It clones the test repositories there from the local cache or GitHub and checks out the revisions named by the dataset. An unavailable revision stops the run.

The driver runs these commands **inside the temporary copy**. Running them in the project root would reuse saved contexts and answers.

```sh
python eval/cceval_ctx.py --part test
python eval/cceval_ctx.py --part test --no-edges
python eval/run_cceval.py run --arms vector,headsup,none,graph_only,headsup_noedges
python eval/run_cceval.py report
```

The printed run directory retains the fresh log at `eval/layer6/runs_test.jsonl` and the report at `eval/results/layer6_cceval.json`. The published results stay in place.
