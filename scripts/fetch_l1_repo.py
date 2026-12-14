"""Fetch and index one Layer 1 replication repository (eval/l1_repos.py). Read-only on GitHub.

  python scripts/fetch_l1_repo.py --repo sentry            # fetch PRs + diffs, clone the snapshot, index it
  python scripts/fetch_l1_repo.py --repo sentry --index    # (re)index only, from the saved manifest

Writes data/l1_<repo>/prs.jsonl, data/l1_<repo>/manifest.json, data/l1_<repo>/pr_index.json (numbers and hashes,
committable for every licence) and data/l1_<repo>.sqlite (namespace l1_<repo>).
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
sys.path.insert(0, str(ROOT / "eval"))

from l1_repos import N_PRS, REPOS, is_source  # noqa: E402


def gh(*a: str, tries: int = 4) -> str:
    for attempt in range(tries):  # the GitHub API sometimes times out on large list queries; retry, do not change them
        try:
            return subprocess.run(["gh", *a], check=True, capture_output=True, text=True, encoding="utf-8").stdout
        except subprocess.CalledProcessError:
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))


def src_diff(cfg: dict, diff: str) -> str:
    keep, out = False, []
    for line in diff.splitlines(keepends=True):
        if line.startswith("diff --git "):
            keep = is_source(cfg, line.split(" b/", 1)[-1].strip())
        if keep:
            out.append(line)
    return "".join(out)


def fetch(name: str) -> dict:
    cfg = REPOS[name]
    out = ROOT / "data" / f"l1_{name}"
    out.mkdir(parents=True, exist_ok=True)
    sha = gh("api", f"repos/{cfg['repo']}/commits/{cfg['branch']}", "--jq", ".sha").strip()
    t0 = time.perf_counter()
    raw = json.loads(gh("pr", "list", "-R", cfg["repo"], "--state", "merged", "--limit", str(cfg["list_limit"]),
                        "--json", "number,title,body,author,mergedAt,files"))
    pool = []
    for pr in raw:
        a = pr.get("author") or {}
        login = a.get("login", "")
        src = sorted(f["path"] for f in pr.get("files") or [] if is_source(cfg, f["path"]))
        if login.endswith("[bot]") or a.get("is_bot") or not src:
            continue
        pool.append({"number": pr["number"], "title": pr["title"], "body": pr.get("body") or "", "author": login,
                     "merged_at": pr["mergedAt"], "code_files": src})
    pool.sort(key=lambda p: p["merged_at"], reverse=True)
    sel = pool[:N_PRS]

    def diff(p):
        for attempt in range(3):
            try:
                return p["number"], src_diff(cfg, gh("pr", "diff", str(p["number"]), "-R", cfg["repo"]))
            except subprocess.CalledProcessError:
                time.sleep(2 * (attempt + 1))
        return p["number"], ""

    with ThreadPoolExecutor(6) as ex:
        diffs = dict(ex.map(diff, sel))
    rows = []
    for p in sorted(sel, key=lambda p: p["number"]):
        p["patch"] = diffs[p["number"]]
        rows.append(p)
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (out / "prs.jsonl").write_text(text, encoding="utf-8")
    index = [{"number": r["number"], "sha256": hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest()}
             for r in rows]
    (out / "pr_index.json").write_text(json.dumps(index, indent=0), encoding="utf-8")
    man = {"repo": cfg["repo"], "snapshot_sha": sha, "listed_merged": len(raw), "eligible": len(pool),
           "selected": len(rows), "authors": len({r["author"] for r in rows}),
           "oldest_merged": min(r["merged_at"] for r in rows), "newest_merged": max(r["merged_at"] for r in rows),
           "empty_source_diffs": sum(1 for r in rows if not r["patch"].strip()),
           "prs_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "fetch_seconds": round(time.perf_counter() - t0, 1),
           "patches_committed": cfg["commit_patches"]}
    (out / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(json.dumps(man, indent=1), flush=True)
    return man


async def index(name: str, man: dict) -> None:
    cfg = REPOS[name]
    clone = ROOT / "vendor" / f"l1-{name}"
    if not (clone / ".git").exists():
        clone.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=clone, check=True)
        subprocess.run(["git", "remote", "add", "origin", f"https://github.com/{cfg['repo']}.git"], cwd=clone, check=True)
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", man["snapshot_sha"]], cwd=clone, check=True)
    subprocess.run(["git", "checkout", "-q", "--force", man["snapshot_sha"]], cwd=clone, check=True)
    from headsup.store import open_graph

    db = ROOT / "data" / f"l1_{name}.sqlite"
    for f in (db, Path(str(db) + "-wal"), Path(str(db) + "-shm")):
        f.unlink(missing_ok=True)
    g = open_graph("sqlite", namespace=f"l1_{name}", sqlite_file=f"l1_{name}.sqlite")
    t0 = time.perf_counter()
    try:
        res = await g.code.index(str(clone), ignore=cfg["ignore"], limits={"files": 20000})
    finally:
        await g.close()
    man["index_seconds"] = round(time.perf_counter() - t0, 1)
    dump = res.model_dump() if hasattr(res, "model_dump") else {}
    man["index"] = {k: v for k, v in dump.items() if isinstance(v, (int, float, str))}
    (ROOT / "data" / f"l1_{name}" / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(name, "indexed in", man["index_seconds"], "s", man["index"], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, choices=sorted(REPOS))
    ap.add_argument("--index", action="store_true", help="index only, from the saved manifest")
    a = ap.parse_args()
    m = (json.loads((ROOT / "data" / f"l1_{a.repo}" / "manifest.json").read_text(encoding="utf-8")) if a.index
         else fetch(a.repo))
    asyncio.run(index(a.repo, m))
