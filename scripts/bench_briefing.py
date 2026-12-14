"""Briefing latency, before and after each speed fix, with an exactness check on every STALE task (205).

Configurations, each on a fresh connection to the same SQLite graph, each warmed once over all tasks first:
  original      : path explanations from one find_path query per (seed, target) pair; SelfGraph SQL as shipped
  +memory_paths : edges loaded once (CodeGraph.load_edges); one in-memory breadth-first search per seed
  +planner_hint : also routes SelfGraph's plain label scans through the existing nodes_label index (store.py)
  +fast_scan    : also swaps in headsup/fastseed.py for SelfGraph's seed scan (candidate upstream patch)

A briefing "matches" when its items, order, tiers, labels and explanation text equal the original's.

  python scripts/bench_briefing.py

Writes eval/results/briefing_speed_sqlite.json. Exits 1 if any configuration changes any briefing.
"""
from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from headsup.brief import brief  # noqa: E402
from headsup.changes import graph_pool  # noqa: E402
from headsup.codegraph import CodeGraph  # noqa: E402
from headsup.prs import load_prs  # noqa: E402
from headsup.store import open_graph  # noqa: E402

CONFIGS = [("original", False, False, False), ("+memory_paths", True, False, False),
           ("+planner_hint", True, True, False), ("+fast_scan", True, True, True)]


def sig(b) -> list:
    return [(it.change.key, it.tier, it.label, tuple(it.why)) for it in b.items]


async def run(tasks, memory: bool, hint: bool, fast: bool):
    from selfgraph import retrieval as R

    assert not getattr(R._index_scores, "_headsup_fast", False) or fast, "configs must run original-first"
    g = open_graph("sqlite", planner_hint=hint, fast_scan=fast)
    cg = CodeGraph(g)
    await cg.load()
    pool = await graph_pool(g)
    t0 = time.perf_counter()
    if memory:
        await cg.load_edges()
    setup = time.perf_counter() - t0
    for t in tasks:  # warm-up: neighbour cache, seed index, SQLite page cache
        await brief(cg, t, pool)
    out, times = [], []
    for t in tasks:
        t0 = time.perf_counter()
        b = await brief(cg, t, pool)
        times.append(time.perf_counter() - t0)
        out.append(sig(b))
    await g.close()
    return out, times, setup


async def main() -> int:
    tasks = [pr.query for _, pr in sorted(load_prs().items())]
    res, base, ok = {"tasks": len(tasks), "configs": []}, None, True
    for name, memory, hint, fast in CONFIGS:
        out, times, setup = await run(tasks, memory, hint, fast)
        base = base or out
        same = sum(a == b for a, b in zip(base, out))
        ok &= same == len(tasks)
        s = sorted(times)
        row = {"config": name, "median_ms": round(statistics.median(s) * 1000, 1),
               "p95_ms": round(s[int(.95 * len(s))] * 1000, 1), "mean_ms": round(statistics.mean(s) * 1000, 1),
               "one_time_setup_s": round(setup, 2), "briefings_identical_to_original": same}
        res["configs"].append(row)
        print(row, flush=True)
    o = res["configs"][0]["median_ms"]
    for row in res["configs"]:
        row["speedup_vs_original"] = round(o / row["median_ms"], 1)
    (ROOT / "eval" / "results" / "briefing_speed_sqlite.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps([(r["config"], r["median_ms"], r["speedup_vs_original"]) for r in res["configs"]]))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
