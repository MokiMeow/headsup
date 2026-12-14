"""Check that headsup/rank.py reproduces the evaluated v2 ranking (arm v2_flat) on all 205 Django Layer 1 queries:
same top-10 metrics per query as eval/results/layer1_sqlite_v2dev_per_query.json. Needs the Django graph
(data/headsup.sqlite). Writes eval/results/rank_v2_check.json."""
from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from headsup.codegraph import CodeGraph  # noqa: E402
from headsup.prs import load_prs, primary_labels, touched_names  # noqa: E402
from headsup.rank import V2Ranker  # noqa: E402
from headsup.store import open_graph  # noqa: E402
from run_layer1 import metrics  # noqa: E402


async def main() -> int:
    prs = load_prs()
    labels = primary_labels(prs)
    nums = sorted(prs)
    cg = CodeGraph(open_graph("sqlite"))
    await cg.load()
    touched = {n: cg.touched_entities(touched_names(prs[n].patch)) for n in nums}
    ranker = V2Ranker({n: prs[n].doc for n in nums})
    Q = ranker.query_vectors([prs[n].query for n in nums])
    saved = json.loads((ROOT / "eval" / "results" / "layer1_sqlite_v2dev_per_query.json").read_text(encoding="utf-8"))
    saved = saved["v2_flat"]
    same, diff, times = 0, [], []
    for i, q in enumerate(nums):
        t = time.perf_counter()
        ranked = await ranker.rank(cg, prs[q].query, [c for c in nums if c != q], touched, qvec=Q[i])
        times.append((time.perf_counter() - t) * 1000)
        m = metrics(ranked, labels[q])
        want = saved[str(q)]
        if all(abs(m[k] - want[k]) < 1e-9 for k in ("recall@5", "precision@5", "ndcg@10", "mrr")):
            same += 1
        else:
            diff.append(q)
    out = {"queries": len(nums), "identical_metrics": same, "differing": diff,
           "median_rank_ms": round(float(np.median(times)), 1)}
    (ROOT / "eval" / "results" / "rank_v2_check.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(out)
    return 0 if same == len(nums) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
