# Draft issue for hydra-db/hydradb (not posted)

**Title:** Local store rejects SelfGraph's write-lease MERGE after the node is OOM-killed mid-write

**Version:** `ghcr.io/hydra-db/hydradb:0.5.0`, `CLOUD_PROVIDER=local`, Docker Desktop on Windows 11 (WSL2).
SelfGraph 0.3.1.dev0 (`HydraDBStore`).

**What happened**
1. Indexing a ~870-file Python repo with `graph.code.index()` and the default SlateDB RAM cache
   (640 MiB) under `--memory=2560m`: the container was killed with exit 137 partway through.
2. After `docker start`, every write from SelfGraph failed on its lease statement
   (`UNWIND $rows AS row MERGE (n {id: row.id}) SET n:_SgWriteLock, ...`) with
   `Neo.DatabaseError.General.UnknownError: internal query execution error` (gql_status 50N42).
   Reads worked. A plain `MATCH (n:Entity) RETURN count(*)` hit the 30 s query limit.
3. Only wiping the local store fixed it.

**Expected:** after a crash, the node recovers from the WAL and accepts writes, or reports what is wrong.

**Also seen**
- `slatedb::garbage_collector` logs `NotImplemented: put_opts with mode PutMode::Update` for
  `LocalFileSystem`, every cycle.
- Anonymous usage reporting is on by default for local runs; worth a mention next to "Run with Docker".

**Workaround that kept memory in bounds:** `GRAPH_SLATE_DB_CACHE_BYTES=268435456` plus
`GRAPH_DATA_CACHE_DIR` on disk, and `GRAPH_MAX_QUERY_RUNTIME_MS=180000` for cold-cache reads.
