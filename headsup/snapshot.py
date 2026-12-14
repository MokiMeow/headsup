"""Start a briefing in well under a second: reuse the prepared indexes while the graph has not changed.

A fresh process (the CLI, or the Claude Code hook, which runs once per prompt) used to rebuild everything a briefing
needs before answering: the name and file tables (CodeGraph.load), the change pool (graph_pool), the call edges
(CodeGraph.load_edges) and SelfGraph's seed index for search. On the Django graph that is about 10 s, for a briefing
that then takes about 13 ms.

`prepared()` saves those structures once, tagged with SelfGraph's write-generation token for the namespace (the same
token SelfGraph uses to invalidate its own seed-index cache: any write to the namespace changes it). The next process
reads the token, and when it matches, loads the saved structures in one read instead of rebuilding them. When the
token differs, or the graph has never been written, it rebuilds and saves again. The briefing code is unchanged, so its
output is identical (tests/test_snapshot.py; scripts/bench_startup.py checks it on all 205 STALE tasks).

The snapshot is a pickle that this process writes under data/cache/ and only this tool reads. It is a local cache,
not an exchange format: never point it at a file from somewhere else.
"""
from __future__ import annotations

import hashlib
import pickle
import time
from pathlib import Path

from .codegraph import CodeGraph

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
_FIELDS = ("by_name", "by_qual", "by_file", "files", "names", "span", "adj")
_VERSION = 1


def _path(graph, label: str) -> Path:
    key = hashlib.sha256(f"{label}|{graph.namespace}|{_VERSION}".encode()).hexdigest()[:16]
    return CACHE / f"prepared-{key}.pkl"


async def prepared(graph, label: str, pool_loader=None, use_cache: bool = True):
    """Return (CodeGraph, change pool or None, info). `label` names the store, e.g. "sqlite:headsup.sqlite"."""
    from selfgraph import _ops
    from selfgraph import retrieval as R

    t0 = time.perf_counter()
    token = await _ops.write_generation(graph.store, graph.namespace)
    path = _path(graph, label)
    cg = CodeGraph(graph)
    if use_cache and token and path.exists():
        try:
            data = pickle.loads(path.read_bytes())
        except Exception:
            data = None
        if data and data.get("token") == token and data.get("version") == _VERSION:
            for f in _FIELDS:
                setattr(cg, f, data["cg"][f])
            if data.get("seed") is not None:
                graph._seed_index[graph.namespace] = (token, data["seed"])
            return cg, data.get("pool"), {"cache": "hit", "seconds": round(time.perf_counter() - t0, 3)}
    await cg.load()
    await cg.load_edges()
    pool = await pool_loader(graph) if pool_loader else None
    seed = await R._seed_index(graph, graph.namespace) if hasattr(R, "_seed_index") else None
    if use_cache and token:
        CACHE.mkdir(parents=True, exist_ok=True)
        blob = pickle.dumps({"version": _VERSION, "token": token, "cg": {f: getattr(cg, f) for f in _FIELDS},
                             "pool": pool, "seed": seed}, protocol=pickle.HIGHEST_PROTOCOL)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(blob)
        tmp.replace(path)
    return cg, pool, {"cache": "miss" if use_cache and token else "off", "seconds": round(time.perf_counter() - t0, 3)}
