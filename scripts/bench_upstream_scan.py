"""Time SelfGraph's own graph.search on three SelfGraph checkouts and record it: main as released, main + the
label-scan patch, main + both patches (docs/upstream.md, patches in docs/upstream/).

  python scripts/bench_upstream_scan.py --selfgraph-git <selfgraph clone> --graph data/l1_pydantic.sqlite \
      --ns l1_pydantic --prs data/l1_pydantic/prs.jsonl

For each state it makes a git worktree of the clone at that state, applies the patch files, copies the graph
(SelfGraph may migrate it), runs 120 searches (PR titles, types Function/Class/Method, k=20) in a fresh subprocess,
and compares hits and scores with main. Writes eval/results/upstream_search_speed.json.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "c727aca6"
PATCHES = [ROOT / "docs" / "upstream" / "0001-sqlite-label-scan.patch", ROOT / "docs" / "upstream" / "0002-seed-scan-tables.patch"]
CHILD = r'''
import asyncio, json, statistics, sys, time
from selfgraph import SelfGraph, SQLiteStore
db, ns, prs = sys.argv[1:4]
queries = [json.loads(l)["title"] for l in open(prs, encoding="utf-8")][:120]
async def main():
    g = SelfGraph(SQLiteStore(db), namespace=ns)
    kw = dict(types=["Function", "Class", "Method"], kinds=["entity"], k=20)
    await g.search(queries[0], **kw)
    ts, res = [], []
    for q in queries:
        t0 = time.perf_counter(); r = await g.search(q, **kw); ts.append((time.perf_counter() - t0) * 1000)
        res.append([[h.id, h.score] for h in r.hits])
    await g.close()
    print(json.dumps({"median_ms": round(statistics.median(ts), 1), "p95_ms": round(sorted(ts)[int(.95 * len(ts))], 1), "hits": res}))
asyncio.run(main())
'''


def run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selfgraph-git", required=True)
    ap.add_argument("--graph", required=True)
    ap.add_argument("--ns", required=True)
    ap.add_argument("--prs", required=True)
    a = ap.parse_args()
    clone = Path(a.selfgraph_git).resolve()
    out = {"base": BASE, "graph": a.graph, "queries": 120, "states": {}}
    with tempfile.TemporaryDirectory() as tmp:
        for name, patches in (("main", []), ("main + label-scan", PATCHES[:1]), ("main + both", PATCHES)):
            wt = Path(tmp) / ("wt_" + str(len(patches)))
            run(["git", "worktree", "add", "--detach", str(wt), BASE], cwd=clone)
            try:
                for p in patches:
                    run(["git", "apply", str(p)], cwd=wt)
                db = Path(tmp) / f"{wt.name}.sqlite"
                shutil.copy(ROOT / a.graph, db)
                code = f"import sys; sys.path.insert(0, r'{wt / 'src'}')\n" + CHILD
                res = json.loads(run([sys.executable, "-c", code, str(db), a.ns, str(ROOT / a.prs)]).strip().splitlines()[-1])
                out["states"][name] = res
                print(f"{name:18} median {res['median_ms']} ms  p95 {res['p95_ms']} ms", flush=True)
            finally:
                run(["git", "worktree", "remove", "--force", str(wt)], cwd=clone)
    ref = out["states"]["main"]["hits"]
    for st in out["states"].values():
        st["identical_to_main"] = st["hits"] == ref
        st["speedup_vs_main"] = round(out["states"]["main"]["median_ms"] / st["median_ms"], 1)
        del st["hits"]
    (ROOT / "eval" / "results" / "upstream_search_speed.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["states"], indent=1))


if __name__ == "__main__":
    main()
