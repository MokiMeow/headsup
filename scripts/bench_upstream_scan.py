"""Time SelfGraph's graph.search with and without the seed tables, on a copy of an indexed graph. Usage:
python bench_upstream_scan.py <sqlite copy> <namespace> <prs.jsonl>"""
import asyncio
import json
import statistics
import sys
import time

from selfgraph import SelfGraph, SQLiteStore, _seedscan


def no_tables(entries):
    return None


async def main(db, ns, prs):
    queries = [json.loads(l)["title"] for l in open(prs, encoding="utf-8")][:120]
    g = SelfGraph(SQLiteStore(db), namespace=ns)
    real = _seedscan.tables
    out = {}
    for name, fn in (("entry loop", no_tables), ("seed tables", real), ("entry loop again", no_tables)):
        _seedscan.tables = fn
        await g.search(queries[0], types=["Function", "Class", "Method"], kinds=["entity"], k=20)
        ts, res = [], []
        for q in queries:
            t0 = time.perf_counter()
            r = await g.search(q, types=["Function", "Class", "Method"], kinds=["entity"], k=20)
            ts.append((time.perf_counter() - t0) * 1000)
            res.append([(h.id, h.score) for h in r.hits])
        out[name] = (statistics.median(ts), res)
        print(f"{name:17} median {statistics.median(ts):7.1f} ms  p95 {sorted(ts)[int(.95 * len(ts))]:7.1f} ms")
    print("identical results:", out["entry loop"][1] == out["seed tables"][1], len(queries), "queries")
    print(f"speedup {out['entry loop'][0] / out['seed tables'][0]:.1f}x")
    await g.close()


asyncio.run(main(*sys.argv[1:]))
