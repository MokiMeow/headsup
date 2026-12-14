"""Exactness and speed of headsup/fastseed.py against SelfGraph's own _index_scores.

For every STALE task text (205), calls both scans on the same seed index and compares every (entity id, score)
pair exactly (float equality, not a tolerance), then compares the end-to-end briefings with and without it.

  python scripts/check_fast_seed.py

Writes eval/results/fast_seed_sqlite.json. Exits 1 on any difference.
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

from headsup import fastseed as F  # noqa: E402
from selfgraph import retrieval as R  # noqa: E402

from headsup.brief import brief  # noqa: E402
from headsup.changes import graph_pool  # noqa: E402
from headsup.codegraph import DECL_TYPES, CodeGraph  # noqa: E402
from headsup.prs import load_prs  # noqa: E402
from headsup.store import open_graph  # noqa: E402


def sig(b) -> list:
    return [(it.change.key, it.tier, it.label, tuple(it.why)) for it in b.items]


async def main() -> int:
    g = open_graph("sqlite", fast_scan=False)
    cg = CodeGraph(g)
    await cg.load()
    pool = await graph_pool(g)
    await cg.load_edges()
    tasks = [pr.query for _, pr in sorted(load_prs().items())]
    orig = getattr(R._index_scores, "_orig", R._index_scores)  # SelfGraph's own scan, never the patch
    assert not getattr(orig, "_headsup_fast", False)
    calls: list[tuple] = []

    def spy(entries, qt, exact, keep):  # capture the real arguments search passes
        calls.append((entries, set(qt), set(exact), keep))
        return orig(entries, qt, exact, keep)

    R._index_scores = spy
    base, t_base = [], []
    for t in tasks:
        t0 = time.perf_counter(); b = await brief(cg, t, pool); t_base.append(time.perf_counter() - t0); base.append(sig(b))
    R._index_scores = orig
    wanted = set(DECL_TYPES) | {"File"}
    mismatch_calls = 0
    t_o, t_f = [], []
    edge = [(set(), set(), None), ({"zz"}, set(), None), ({"get", "the", "a"}, {"get"}, None),
            ({"slugify", "html"}, {"slugify"}, lambda e: e.type in wanted), ({"é"}, set(), None)]
    for entries, qt, exact, keep in calls + [(calls[0][0], *x) for x in edge]:
        t0 = time.perf_counter(); a = orig(entries, qt, exact, keep); t1 = time.perf_counter()
        b = F.index_scores(entries, qt, exact, keep, _orig=orig); t2 = time.perf_counter()
        t_o.append(t1 - t0); t_f.append(t2 - t1)
        if sorted((e.id, s) for e, s in a) != sorted((e.id, s) for e, s in b):
            mismatch_calls += 1
    F.install()
    fast, t_fast = [], []
    for t in tasks:
        t0 = time.perf_counter(); b = await brief(cg, t, pool); t_fast.append(time.perf_counter() - t0); fast.append(sig(b))
    same = sum(x == y for x, y in zip(base, fast))
    med = lambda x: round(statistics.median(x) * 1000, 2)
    p95 = lambda x: round(sorted(x)[int(.95 * len(x))] * 1000, 2)
    res = {"tasks": len(tasks), "entities_indexed": len(calls[0][0]), "scan_calls_compared": len(t_o),
           "scan_calls_identical": len(t_o) - mismatch_calls,
           "scan_original_median_ms": med(t_o), "scan_fast_median_ms": med(t_f[1:]),
           "scan_fast_first_call_ms_incl_build": round(t_f[0] * 1000, 1),
           "scan_speedup_median": round(statistics.median(t_o) / statistics.median(t_f[1:]), 1),
           "briefing_before_median_ms": med(t_base), "briefing_before_p95_ms": p95(t_base),
           "briefing_after_median_ms": med(t_fast), "briefing_after_p95_ms": p95(t_fast),
           "briefings_identical": same,
           "note": "briefing_before already includes the in-memory path search (check_fastpath.py); "
                   "the database-path briefing median is in fastpath_sqlite.json"}
    (ROOT / "eval" / "results" / "fast_seed_sqlite.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
    await g.close()
    return 0 if (mismatch_calls == 0 and same == len(tasks)) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
