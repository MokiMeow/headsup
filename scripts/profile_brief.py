"""Time each stage of a briefing (cold and warm) on the Django demo graph.

  python scripts/profile_brief.py [--store sqlite|hydradb]
"""
from __future__ import annotations

import argparse
import asyncio
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from headsup import brief as B  # noqa: E402
from headsup.changes import graph_pool, stale_pool  # noqa: E402
from headsup.codegraph import CodeGraph  # noqa: E402
from headsup.store import open_graph  # noqa: E402
from headsup.web import EXAMPLES  # noqa: E402


async def main(store: str) -> None:
    g = open_graph(store)
    t0 = time.perf_counter()
    cg = CodeGraph(g)
    await cg.load()
    t_load = time.perf_counter() - t0
    t0 = time.perf_counter()
    pool = await graph_pool(g) or stale_pool()
    t_pool = time.perf_counter() - t0
    print(f"load {t_load:.2f}s, change pool {t_pool:.2f}s ({len(pool)} changes)")
    calls = {"find_path": 0, "neighbors": 0}
    fp, nb = g.find_path, g.neighbors

    async def cfp(*a, **k):
        calls["find_path"] += 1
        return await fp(*a, **k)

    async def cnb(*a, **k):
        calls["neighbors"] += 1
        return await nb(*a, **k)

    g.find_path, g.neighbors = cfp, cnb
    for rnd in ("cold", "warm"):
        times = []
        for task in EXAMPLES:
            t0 = time.perf_counter()
            b = await B.brief(cg, task, pool)
            times.append(time.perf_counter() - t0)
        print(f"{rnd}: per briefing median {statistics.median(times) * 1000:.0f} ms, max {max(times) * 1000:.0f} ms; "
              f"graph calls so far {calls}")
    await g.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="sqlite")
    asyncio.run(main(ap.parse_args().store))
