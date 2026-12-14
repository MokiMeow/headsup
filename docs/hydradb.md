# Running HeadsUp on HydraDB (local, Docker)

Tested with `ghcr.io/hydra-db/hydradb:0.5.0` on Windows 11, Docker Desktop with WSL2.

```powershell
New-Item -ItemType Directory -Force .hydradb\store, .hydradb\cache
# write a random token to .hydradb\auth-token (one line), then:
docker run -d --name hydradb --memory=3g --memory-swap=3g `
  -p 127.0.0.1:7687:7687 -p 127.0.0.1:9090:9090 `
  -v "$PWD\.hydradb\store:/data" -v "$PWD\.hydradb\cache:/cache" `
  -v "$PWD\.hydradb\auth-token:/run/secrets/auth-token:ro" `
  -e GRAPH_SLATE_DB_CACHE_BYTES=268435456 -e GRAPH_DATA_CACHE_DIR=/cache -e GRAPH_DATA_CACHE_BYTES=1073741824 `
  -e GRAPH_USAGE_REPORT_ENABLED=false -e CLOUD_PROVIDER=local -e LOCAL_PATH=/data `
  -e GRAPH_NAMESPACE=default -e GRAPH_ID=default -e GRAPH_CELL_ID=cell-0 -e GRAPH_CELLS=cell-0 -e GRAPH_NODE_ID=node-0 `
  -e GRAPH_ADVERTISED_BOLT_ADDR=127.0.0.1:7687 -e GRAPH_BOLT_NODE_ADDRESSES=node-0=127.0.0.1:7687 `
  -e GRAPH_AUTH_TOKEN_FILE=/run/secrets/auth-token -e GRAPH_ALLOW_PLAINTEXT=true `
  ghcr.io/hydra-db/hydradb:0.5.0
curl http://127.0.0.1:9090/readyz
python scripts/index_django.py --store hydradb
```

## What we hit
- **Out of memory on a laptop.** With the default 640 MiB SlateDB RAM cache and a 2.5 GB container cap,
  the node was killed (exit 137) partway through indexing Django. A 256 MiB RAM cache plus a disk cache
  (`GRAPH_DATA_CACHE_DIR`) kept it under the cap.
- **After that kill, the store would not take SelfGraph's write lease** (`internal query execution error`
  on the lease MERGE, every retry). We wiped the local store and re-indexed. Worth an upstream issue.
- **Usage reporting is on by default.** Set `GRAPH_USAGE_REPORT_ENABLED=false` for local runs.
- Full scans (`MATCH (n:Entity) RETURN count(*)`) can pass the 30 s query limit with a small cache.
  HeadsUp never runs one at query time.
