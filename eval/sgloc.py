"""Layer 5 split: SelfGraph's own issues (eval/PREREG_SGLOC.md). Same interface as run_swebench's helpers."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "vendor" / "selfgraph-src"
IGNORE = ["tests/", "typescript/", "docs/", "examples/", "benchmarks/", "scripts/", "eval/", ".github/"]


def is_candidate(path: str) -> bool:
    return path.startswith("src/selfgraph/") and path.endswith(".py")


def instances() -> list[dict]:
    rows = [json.loads(l) for l in (ROOT / "data" / "sgloc" / "instances.jsonl").read_text(encoding="utf-8").splitlines()]
    return sorted(rows, key=lambda r: (r["created_at"], r["instance_id"]))


def checkout(sha: str, wt: Path) -> dict[str, str]:
    if not wt.exists():
        subprocess.run(["git", "worktree", "add", "--detach", str(wt), sha], cwd=SRC, check=True, capture_output=True)
    for attempt in range(4):
        r = subprocess.run(["git", "checkout", "-f", "--detach", sha], cwd=wt, capture_output=True, text=True)
        if r.returncode == 0:
            break
        time.sleep(3 * (attempt + 1))
    else:
        raise RuntimeError(f"checkout {sha} failed: {r.stderr[-300:]}")
    out = subprocess.run(["git", "ls-tree", "-r", "HEAD", "src"], cwd=wt, check=True, capture_output=True,
                         text=True).stdout
    files = {}
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        if is_candidate(path):
            files[path] = meta.split()[2]
    return files


def frame_path(raw: str) -> str:
    cut = raw.rfind("selfgraph/")
    return "src/" + raw[cut:] if cut >= 0 else raw
