"""Where does indexing into HydraDB spend its time? Counts and times every bolt query during code.index.

  python scripts/profile_hydra_index.py --repo vendor/l1-black [--ns prof_black]

Indexes the repository into a throwaway HydraDB namespace (deleted first), then prints the slowest query shapes.
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


async def main(repo: str, ns: str, store: str) -> None:
    from headsup.store import open_graph

    g = open_graph(store, namespace=ns, sqlite_file=f"{ns}.sqlite") if store == "sqlite" else open_graph(store, namespace=ns)
    st = g.store
    stats: dict[str, list] = collections.defaultdict(lambda: [0, 0.0, 0])
    target = None
    for name in ("_run", "_execute", "_fetch", "_write", "_rows"):
        if hasattr(st, name):
            target = name
            break
    print("store", type(st).__name__, "hooked", target)
    orig = getattr(st, target)

    def shape(q: str) -> str:
        q = re.sub(r"\s+", " ", str(q))
        return q[:150]

    if asyncio.iscoroutinefunction(orig):
        async def hooked(q, *a, **k):
            t0 = time.perf_counter()
            r = await orig(q, *a, **k)
            s = stats[shape(q)]
            s[0] += 1; s[1] += time.perf_counter() - t0
            p = a[0] if a else k.get("params") or k.get("parameters")
            if isinstance(p, dict):
                s[2] += sum(len(v) for v in p.values() if isinstance(v, list))
            return r
    else:
        def hooked(q, *a, **k):
            t0 = time.perf_counter()
            r = orig(q, *a, **k)
            s = stats[shape(q)]
            s[0] += 1; s[1] += time.perf_counter() - t0
            return r
    setattr(st, target, hooked)
    t0 = time.perf_counter()
    res = await g.code.index(repo, ignore=["tests/", "docs/", "scripts/", "gallery/", "action/", "profiling/", ".github/"],
                             limits={"files": 20000})
    total = time.perf_counter() - t0
    await g.close()
    q_time = sum(v[1] for v in stats.values())
    print(f"index {total:.1f}s, {sum(v[0] for v in stats.values())} queries, {q_time:.1f}s inside queries")
    for q, (n, t, rows) in sorted(stats.items(), key=lambda kv: -kv[1][1])[:12]:
        print(f"{t:7.2f}s {n:6d}x rows~{rows:7d}  {q}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(ROOT / "vendor" / "l1-black"))
    ap.add_argument("--ns", default="prof_black")
    ap.add_argument("--store", default="hydradb")
    a = ap.parse_args()
    asyncio.run(main(a.repo, a.ns, a.store))
