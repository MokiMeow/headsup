# HeadsUp | Judges' questions

### 1. Did you give vector search a fair shot?

The baseline combines BM25 and bge-small embeddings by reciprocal rank fusion. In Layer 1 both methods see identical candidate text and patches. HeadsUp also gets a frozen code index. In Layer 4 both methods choose from the same code units and file outlines under an 8,000-token limit. A control removes edges while keeping the code lookup. See the [Layer 1](../eval/PREREG.md) and [Layer 4](../eval/PREREG_LAYER4.md) protocols.

### 2. Did you change models or prompts between conditions?

The [rename pilot](../eval/PREREG_LAYER2.md) used gpt-6.1-sol at low effort throughout the main run. HeadsUp added a reason to each item. We kept the earlier prompt trials separate. [Layer 4](../eval/PREREG_LAYER4.md) holds the model and task prompt fixed across arms. The declared gpt-6.3-astra replication compares only HeadsUp and vector on the same saved contexts.

### 3. Could the fix have leaked into retrieval or grading?

[Layer 1](../eval/PREREG.md) hides the query patch and file list, but the candidate pool is retrospective. [Layer 4](../eval/PREREG_LAYER4.md) uses the issue and base checkout. Python's AST supplies labels independently of SelfGraph. We saw 29 Lite retrieval cases before freezing that protocol. [Layer 5](../eval/PREREG_SGLOC.md) uses the merge's first parent and excludes PR text and later comments. Model memory remains possible.

### 4. Why doesn't the graph win on Django?

[Layer 1](../eval/RESULTS.md) rewards shared files. Following a caller into another file can hurt. Recall@5 was 0.316 with traversal and 0.323 without it. In the 12-task pilot the tickets named the helpers, so both briefings found 11 renames. On [early Layer 4 rows](../eval/PREREG_SGLOC.md), the issue alone gave about 95% correct files, consistent with memorization. [L4: HeadsUp vs vector function recall@5, 95% CI for difference]

### 5. Are the 31 SelfGraph overlaps real conflicts?

We never tested those merges. Six pairs share no indexed source file but have a direct graph link. They cover 4 distinct edges. The [report](live/hydra-db-selfgraph.md) names real authors. The [scanner](../scripts/live_repo.py) maps diffs to HEAD, so old branches can map poorly. It skips tests, docs and examples. Django team names are [simulated](../headsup/changes.py).

### 6. What does each question cost, including the agent's time?

The [briefing](../README.md) takes about 1 to 4 seconds after loading, without an LLM call. Median [pilot](../eval/RESULTS.md) task times were 63 seconds blind, 254 with vector and 200 with HeadsUp. The model runs used a subscription. [Usage logs](../eval/run_layer4.py) track tokens and seconds. Indexing and server costs are separate.

### 7. Why can't I just use `git log`?

You can, if you know the path and care about committed history. Start with a ticket instead. [HeadsUp](../headsup/codegraph.py) resolves names, follows callers and checks [loaded changes](../headsup/changes.py), including supplied open PRs. It can miss unresolved names and changes absent from that snapshot.

### 8. Can it handle an engineering organization?

We haven't measured that. The [Django index](../README.md) covers 869 files and over 30,000 entities. The [web server](../headsup/web.py) loads the change pool at startup and handles requests serially. [Local indexing](hydradb.md) hit a memory limit until we reduced the RAM cache and added disk caching. Shared load and freshness need testing.

### 9. Why use this alongside Rosentic or Atlassian Rovo?

Rosentic can compare definitions and call sites across existing branches. Rovo helps teams search company knowledge. HeadsUp starts before there's a branch. Give it a ticket and a date to get relevant PRs with owners and paths. This is a [workflow comparison](business.md), with no head-to-head benchmark.

### 10. What's specific to HydraDB if SQLite works too?

[`HydraDBStore`](../headsup/store.py) puts code and [dated PR facts](../scripts/ingest_changes.py) on a shared node. SelfGraph supplies indexing and traversal. The ranking also runs locally. After the case fix, [HydraDB](../eval/results/layer1_hydradb_v2fix.json) and [SQLite](../eval/results/layer1_sqlite_v2fix.json) matched on recall@5 and precision@5. Eight of 205 per-query records differed. We haven't shown a speed advantage.
