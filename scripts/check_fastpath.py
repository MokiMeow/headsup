"""Equivalence and speed: briefings with path explanations from find_path queries (database) vs the in-memory
breadth-first search over edges loaded once (CodeGraph.load_edges). Runs every STALE task text (205).

  python scripts/check_fastpath.py [--store sqlite|hydradb] [--limit N]

Writes eval/results/fastpath_<store>.json. Exits 1 if any briefing differs in items, order, tiers or labels.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from headsup.brief import brief  # noqa: E402
from headsup.changes import graph_pool, stale_pool  # noqa: E402
from headsup.codegraph import CodeGraph  # noqa: E402
from headsup.prs import load_prs  # noqa: E402
from headsup.store import open_graph  # noqa: E402


def key(b) -> list:
    return [(it.change.key, it.tier, it.label, len(it.why)) for it in b.items]


async def main(store: str, limit: int | None) -> int:
    g = open_graph(store)
    cg = CodeGraph(g)
    await cg.load()
    pool = await graph_pool(g) or stale_pool()
    tasks = [pr.query for _, pr in sorted(load_prs().items())][:limit]
    for t in tasks:  # warm the neighbour cache so both runs pay the same walk cost
        await cg.walk(sorted((await cg.seeds(t, prose_names=True)).ids), traverse=True)
    db, mem, same_items, same_why = [], [], 0, 0
    diffs = []
    out_db = []
    for t in tasks:
        t0 = time.perf_counter(); b = await brief(cg, t, pool); db.append(time.perf_counter() - t0); out_db.append(b)
    t0 = time.perf_counter()
    await cg.load_edges()
    t_edges = time.perf_counter() - t0
    for t, a in zip(tasks, out_db):
        t0 = time.perf_counter(); b = await brief(cg, t, pool); mem.append(time.perf_counter() - t0)
        if key(a) == key(b):
            same_items += 1
            same_why += all(x.why == y.why for x, y in zip(a.items, b.items))
        else:
            diffs.append({"task": t[:80], "db": key(a), "memory": key(b)})
    res = {"store": store, "tasks": len(tasks), "edges_load_s": round(t_edges, 2),
           "adjacency_nodes": len(cg.adj), "adjacency_edges": sum(map(len, cg.adj.values())) // 2,
           "db_median_ms": round(statistics.median(db) * 1000, 1), "db_p95_ms": round(sorted(db)[int(.95 * len(db))] * 1000, 1),
           "memory_median_ms": round(statistics.median(mem) * 1000, 1), "memory_p95_ms": round(sorted(mem)[int(.95 * len(mem))] * 1000, 1),
           "speedup_median": round(statistics.median(db) / statistics.median(mem), 1),
           "same_items_tiers_labels": same_items, "same_explanation_text": same_why, "diffs": diffs[:20]}
    (ROOT / "eval" / "results" / f"fastpath_{store}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "diffs"}, indent=1))
    await g.close()
    return 0 if not diffs else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="sqlite")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    raise SystemExit(asyncio.run(main(a.store, a.limit)))
