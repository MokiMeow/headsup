"""Cold start with and without the snapshot (headsup/snapshot.py), and identical briefings on all 205 STALE tasks.

  python scripts/bench_startup.py

Measures, in fresh subprocesses, the wall time of `python -m headsup.cli brief` with the cache cold (deleted) and warm,
then compares the briefings a fresh build and a snapshot load produce for every task. Writes
eval/results/startup_sqlite.json. Exits 1 on any difference.
"""
from __future__ import annotations

import asyncio
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from headsup.brief import brief  # noqa: E402
from headsup.changes import graph_pool  # noqa: E402
from headsup.prs import load_prs  # noqa: E402
from headsup.snapshot import CACHE, prepared  # noqa: E402
from headsup.store import open_graph  # noqa: E402

TASK = "Make slugify keep unicode letters"


def cli_seconds() -> float:
    t0 = time.perf_counter()
    subprocess.run([sys.executable, "-m", "headsup.cli", "brief", "--store", "sqlite", TASK], cwd=ROOT, check=True,
                   capture_output=True)
    return time.perf_counter() - t0


def sig(b) -> list:
    return [(it.change.key, it.tier, it.label, tuple(it.why)) for it in b.items]


async def briefings(use_cache: bool) -> tuple[list, dict]:
    g = open_graph("sqlite")
    try:
        cg, pool, info = await prepared(g, g._headsup_label, graph_pool, use_cache=use_cache)
        return [sig(await brief(cg, t, pool)) for t in TASKS], info
    finally:
        await g.close()


TASKS = [pr.query for _, pr in sorted(load_prs().items())]


def main() -> int:
    for f in CACHE.glob("prepared-*.pkl"):
        f.unlink()
    cold = cli_seconds()  # builds and saves the snapshot
    warm = [cli_seconds() for _ in range(5)]
    fresh, info_fresh = asyncio.run(briefings(use_cache=False))
    cached, info_cached = asyncio.run(briefings(use_cache=True))
    same = sum(a == b for a, b in zip(fresh, cached))
    res = {"cli_cold_cache_s": round(cold, 2), "cli_warm_cache_median_s": round(statistics.median(warm), 2),
           "prepare_fresh_s": info_fresh["seconds"], "prepare_from_snapshot_s": info_cached["seconds"],
           "snapshot_cache": info_cached["cache"], "tasks": len(TASKS), "briefings_identical": same}
    (ROOT / "eval" / "results" / "startup_sqlite.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
    return 0 if same == len(TASKS) and info_cached["cache"] == "hit" else 1


if __name__ == "__main__":
    raise SystemExit(main())
