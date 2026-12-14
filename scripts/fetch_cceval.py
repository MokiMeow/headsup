"""Layer 6 data: resolve, clone and check out CrossCodeEval repositories; write the frozen task lists.

  python scripts/fetch_cceval.py          # eval/PREREG_CCEVAL.md, "Instances"

Usability is decided by cloning only. Nothing here looks at completions or scores.
"""
from __future__ import annotations

import json
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "cceval"
REPOS = ROOT / "vendor" / "cceval-repos"
STATUS = DATA / "repo_status.json"


def gh_exists(full: str) -> bool:
    r = subprocess.run(["gh", "api", f"repos/{full}", "--jq", ".full_name"], capture_output=True, text=True)
    return r.returncode == 0


def resolve(name: str) -> tuple[str | None, str]:
    stem, sha = name.rsplit("-", 1)
    parts = stem.split("-")
    for i in range(1, len(parts)):
        full = "-".join(parts[:i]) + "/" + "-".join(parts[i:])
        if gh_exists(full):
            return full, sha
    return None, sha


def fetch(name: str) -> dict:
    dest = REPOS / name
    if (dest / ".ok").exists():
        return {"name": name, "ok": True, "repo": (dest / ".ok").read_text().strip()}
    full, sha = resolve(name)
    if not full:
        return {"name": name, "ok": False, "why": "not found on GitHub"}
    if not dest.exists():
        r = subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout",
                            f"https://github.com/{full}.git", str(dest)], capture_output=True, text=True,
                           env={**__import__("os").environ, "GIT_TERMINAL_PROMPT": "0"})
        if r.returncode:
            return {"name": name, "ok": False, "why": "clone failed"}
    r = subprocess.run(["git", "checkout", "-q", "-f", sha], cwd=dest, capture_output=True, text=True)
    if r.returncode:
        return {"name": name, "ok": False, "why": "commit not found"}
    (dest / ".ok").write_text(full)
    return {"name": name, "ok": True, "repo": full}


def main() -> None:
    rows = [json.loads(l) for l in (DATA / "python" / "line_completion.jsonl").open(encoding="utf-8")]
    ids = sorted(r["metadata"]["task_id"] for r in rows)
    repo_of = {r["metadata"]["task_id"]: r["metadata"]["repository"] for r in rows}
    order = ids[:]
    random.Random(42).shuffle(order)
    REPOS.mkdir(parents=True, exist_ok=True)
    status = json.loads(STATUS.read_text()) if STATUS.exists() else {}
    test, dev = [], []
    pos = 0
    with ThreadPoolExecutor(6) as ex:
        while len(test) + len(dev) < 500 and pos < len(order):
            chunk = order[pos:pos + 60]
            pos += 60
            need = sorted({repo_of[t] for t in chunk} - set(status))
            for res in ex.map(fetch, need):
                status[res["name"]] = res
                print(("ok  " if res["ok"] else "SKIP") + f" {res['name']} {res.get('why', '')}", flush=True)
            for t in chunk:
                if status[repo_of[t]]["ok"] and len(test) + len(dev) < 500:
                    (test if len(test) < 400 else dev).append(t)
    STATUS.write_text(json.dumps(status, indent=1), encoding="utf-8")
    (DATA / "test400.json").write_text(json.dumps(test, indent=0), encoding="utf-8")
    (DATA / "dev100.json").write_text(json.dumps(dev, indent=0), encoding="utf-8")
    bad = sum(1 for s in status.values() if not s["ok"])
    print(f"test {len(test)} dev {len(dev)}; repos tried {len(status)}, unusable {bad}; tasks scanned {pos}")


if __name__ == "__main__":
    main()
