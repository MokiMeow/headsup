"""HydraDB vs SQLite parity on the frozen Layer 6 subset: the first 50 ids of data/cceval/test400.json.

  python scripts/parity.py            # build missing contexts on both stores, then compare; exit 1 on any mismatch
  python scripts/parity.py --check    # verify published hashes and any local contexts, read-only

Building on HydraDB needs the local node from `make hydradb` (bolt on 127.0.0.1:7687). Writes
eval/results/layer6_hydradb_parity.json with full SHA-256 hashes of both context fields per task and timing per store.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
N = 50
FIELDS = ("graph_only", "headsup")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def subset():
    return read(ROOT / "data/cceval/test400.json")[:N]


def check() -> int:
    ids = subset()
    report = read(ROOT / "eval/results/layer6_hydradb_parity.json")
    manifest = read(ROOT / "eval/results/layer6_context_manifest.json")
    if (len(set(ids)) != N or [row["task"] for row in report["tasks"]] != ids
            or report["n"] != N or report["identical"] != N or report["missing"] or report["mismatched"]
            or report["compared_fields"] != list(FIELDS)):
        raise ValueError(f"Expected complete parity for the first {N} test tasks and both fields")

    local = 0
    for row in report["tasks"]:
        tid = row["task"]
        name = tid.replace("/", "__")
        if row["identical"] is not True:
            raise ValueError(f"{tid} marked as mismatched")
        for store, folder in (("sqlite", "ctx_test"), ("hydradb", "ctx_test_hydradb")):
            path = ROOT / "eval/layer6" / folder / f"{name}.json"
            expected = manifest[folder][name]
            for field in FIELDS:
                digest = row[f"sha256_{field}_{store}"]
                if (not re.fullmatch("[0-9a-f]{64}", digest) or digest != row[f"sha256_{field}_sqlite"]
                        or digest != expected[field]):
                    raise ValueError(f"Published hash mismatch for {tid} {store} {field}")
            if path.is_file():
                context = read(path)
                for field in FIELDS:
                    if sha(context[field]) != expected[field]:
                        raise ValueError(f"Local hash mismatch for {tid} {store} {field}")
                    local += 1
    print(f"parity: {N} tasks match across stores and manifest, {local} local hashes checked")
    return 0


def compare() -> int:
    ids = subset()
    rows, bad, missing = [], [], []
    for tid in ids:
        name = tid.replace("/", "__") + ".json"
        a_p, b_p = ROOT / "eval/layer6/ctx_test" / name, ROOT / "eval/layer6/ctx_test_hydradb" / name
        if not (a_p.exists() and b_p.exists()):
            missing.append(tid)
            continue
        a, b = json.loads(a_p.read_text(encoding="utf-8")), json.loads(b_p.read_text(encoding="utf-8"))
        same = all(a[f] == b[f] for f in FIELDS)
        if not same:
            bad.append(tid)
        rows.append({"task": tid, "identical": same,
                     **{f"sha256_{f}_sqlite": sha(a[f]) for f in FIELDS}, **{f"sha256_{f}_hydradb": sha(b[f]) for f in FIELDS},
                     "sqlite_s": a["seconds"], "hydradb_s": b["seconds"]})
    timing = {}
    for store in ("sqlite", "hydradb"):
        for k in ("index", "retrieve"):
            v = sorted(r[f"{store}_s"][k] for r in rows)
            if v:
                timing[f"{store}_{k}_median_s"] = round(statistics.median(v), 3)
                timing[f"{store}_{k}_p95_s"] = round(v[min(len(v) - 1, int(0.95 * len(v)))], 3)
    out = {"subset": f"first {N} ids of data/cceval/test400.json", "n": len(rows), "identical": len(rows) - len(bad),
           "mismatched": bad, "missing": missing, "compared_fields": list(FIELDS), "timing": timing, "tasks": rows}
    (ROOT / "eval/results/layer6_hydradb_parity.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"parity: {out['identical']} of {len(rows)} identical, {len(missing)} missing; timing {timing}")
    return 1 if bad or missing else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    if ap.parse_args().check:
        try:
            return check()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    sys.path.insert(0, str(ROOT / "eval"))
    import cceval_ctx  # needs SelfGraph, tiktoken and the CrossCodeEval checkouts (make setup)

    asyncio.run(cceval_ctx.main("test", "sqlite", N))
    asyncio.run(cceval_ctx.main("test", "hydradb", N))
    return compare()


if __name__ == "__main__":
    raise SystemExit(main())
