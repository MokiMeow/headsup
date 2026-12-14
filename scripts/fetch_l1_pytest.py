"""Fetch and index the Layer 1 replication set on pytest (protocol: eval/PREREG_L1_PYTEST.md). Read-only on GitHub.

  python scripts/fetch_l1_pytest.py            # fetch PRs + diffs, clone the snapshot, index it
  python scripts/fetch_l1_pytest.py --index    # (re)index only, from data/l1_pytest/manifest.json

Writes data/l1_pytest/prs.jsonl, data/l1_pytest/manifest.json and data/l1_pytest.sqlite (namespace l1_pytest).
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

REPO = "pytest-dev/pytest"
N_PRS = 250
OUT = ROOT / "data" / "l1_pytest"
CLONE = ROOT / "vendor" / "l1-pytest"
IGNORE = ["testing/", "doc/", "bench/", "scripts/", "extra/", "changelog/", ".github/"]


def gh(*a: str) -> str:
    return subprocess.run(["gh", *a], check=True, capture_output=True, text=True, encoding="utf-8").stdout


def is_src(path: str) -> bool:
    return path.startswith(("src/_pytest/", "src/pytest/")) and path.endswith(".py") and "/tests/" not in path


def src_diff(diff: str) -> str:
    """Keep only the per-file sections of a unified diff whose path is a non-test source file."""
    keep, out = False, []
    for line in diff.splitlines(keepends=True):
        if line.startswith("diff --git "):
            path = line.split(" b/", 1)[-1].strip()
            keep = is_src(path)
        if keep:
            out.append(line)
    return "".join(out)


def fetch() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    sha = gh("api", f"repos/{REPO}/commits/main", "--jq", ".sha").strip()
    t0 = time.perf_counter()
    raw = json.loads(gh("pr", "list", "-R", REPO, "--state", "merged", "--limit", "1200",
                        "--json", "number,title,body,author,mergedAt,files"))
    pool = []
    for pr in raw:
        login = (pr.get("author") or {}).get("login", "")
        files = [f["path"] for f in pr.get("files") or []]
        src = sorted(f for f in files if is_src(f))
        if login.endswith("[bot]") or (pr.get("author") or {}).get("is_bot") or not src:
            continue
        pool.append({"number": pr["number"], "title": pr["title"], "body": pr.get("body") or "", "author": login,
                     "merged_at": pr["mergedAt"], "code_files": src})
    pool.sort(key=lambda p: p["merged_at"], reverse=True)
    sel = pool[:N_PRS]

    def diff(p):
        return p["number"], src_diff(gh("pr", "diff", str(p["number"]), "-R", REPO))

    with ThreadPoolExecutor(6) as ex:
        diffs = dict(ex.map(diff, sel))
    rows = []
    for p in sorted(sel, key=lambda p: p["number"]):
        p["patch"] = diffs[p["number"]]
        rows.append(p)
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (OUT / "prs.jsonl").write_text(text, encoding="utf-8")
    man = {"repo": REPO, "snapshot_sha": sha, "listed_merged": len(raw), "eligible": len(pool), "selected": len(rows),
           "authors": len({r["author"] for r in rows}), "oldest_merged": rows and min(r["merged_at"] for r in rows),
           "newest_merged": rows and max(r["merged_at"] for r in rows),
           "empty_source_diffs": sum(1 for r in rows if not r["patch"].strip()),
           "prs_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "fetch_seconds": round(time.perf_counter() - t0, 1)}
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(json.dumps(man, indent=1))
    return man


async def index(man: dict) -> None:
    sha = man["snapshot_sha"]
    if not (CLONE / ".git").exists():
        CLONE.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=CLONE, check=True)
        subprocess.run(["git", "remote", "add", "origin", f"https://github.com/{REPO}.git"], cwd=CLONE, check=True)
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", sha], cwd=CLONE, check=True)
    subprocess.run(["git", "checkout", "-q", "--force", sha], cwd=CLONE, check=True)
    from headsup.store import open_graph

    db = ROOT / "data" / "l1_pytest.sqlite"
    for f in (db, db.with_suffix(".sqlite-wal"), db.with_suffix(".sqlite-shm")):
        f.unlink(missing_ok=True)
    g = open_graph("sqlite", namespace="l1_pytest", sqlite_file="l1_pytest.sqlite")
    t0 = time.perf_counter()
    try:
        res = await g.code.index(str(CLONE), ignore=IGNORE, limits={"files": 5000})
    finally:
        await g.close()
    man["index_seconds"] = round(time.perf_counter() - t0, 1)
    man["index"] = {k: v for k, v in (res.model_dump() if hasattr(res, "model_dump") else {}).items()
                    if isinstance(v, (int, float, str))}
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print("indexed in", man["index_seconds"], "s", man["index"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", action="store_true", help="index only, from the saved manifest")
    a = ap.parse_args()
    m = json.loads((OUT / "manifest.json").read_text(encoding="utf-8")) if a.index else fetch()
    asyncio.run(index(m))
