"""HeadsUp vs hybrid on every Layer 1 dataset run so far: paired bootstrap per metric (10,000 resamples, seed 42).

  python scripts/l1_compare.py [--arm headsup] [--base hybrid]

Reads eval/results/layer1[_<repo>]_sqlite[_v2fix]_per_query.json. Writes eval/results/layer1_all_repos.json.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [("django (run 1, record)", "layer1_sqlite_per_query.json"), ("django (v2 dev run)", "layer1_sqlite_v2dev_per_query.json"),
         ("pytest (v2 dev run)", "layer1_pytest_sqlite_v2dev_per_query.json"),
         ("black (held-out)", "layer1_black_sqlite_heldout_per_query.json"),
         ("pydantic (held-out)", "layer1_pydantic_sqlite_heldout_per_query.json"),
         ("sentry (held-out)", "layer1_sentry_sqlite_heldout_per_query.json")]
METRICS = ["recall@5", "precision@5", "ndcg@10", "mrr"]


def boot(a, b, n=10_000, seed=42):
    rng = random.Random(seed)
    d = [x - y for x, y in zip(a, b)]
    m = len(d)
    ms = sorted(sum(d[rng.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return {"diff": round(sum(d) / m * 100, 2), "lo": round(ms[int(.025 * n)] * 100, 2), "hi": round(ms[int(.975 * n) - 1] * 100, 2),
            "wins": sum(x > 0 for x in d), "losses": sum(x < 0 for x in d)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="headsup")
    ap.add_argument("--base", default="hybrid")
    a = ap.parse_args()
    out = {}
    for name, f in FILES:
        p = ROOT / "eval" / "results" / f
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if a.arm not in d:
            continue
        qs = sorted(d[a.base])
        row = {"queries": len(qs)}
        for k in METRICS:
            x = [d[a.arm][q][k] for q in qs]
            y = [d[a.base][q][k] for q in qs]
            row[k] = {"arm": round(sum(x) / len(x), 4), "base": round(sum(y) / len(y), 4), **boot(x, y)}
        out[name] = row
        cells = "  ".join(f"{k} {row[k]['diff']:+.1f} [{row[k]['lo']:+.1f},{row[k]['hi']:+.1f}]{'*' if row[k]['lo'] > 0 or row[k]['hi'] < 0 else ' '}"
                          for k in METRICS)
        print(f"{name:24} n={len(qs):3}  {cells}")
    tag = "" if (a.arm, a.base) == ("headsup", "hybrid") else f"_{a.arm}_vs_{a.base}"
    (ROOT / "eval" / "results" / f"layer1_all_repos{tag}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
