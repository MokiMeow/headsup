"""Fetch the pinned inputs from eval/manifest.json into vendor/ (skips what is already there)."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V = ROOT / "vendor"
REPOS = {
    "stale_bench": ("https://github.com/illinoisdata/STALE-bench.git", "STALE-bench"),
    "selfgraph": ("https://github.com/hydra-db/selfgraph.git", "selfgraph"),
    "hydradb": ("https://github.com/hydra-db/hydradb.git", "hydradb"),
}


def sh(*a, cwd=None):
    print("+", " ".join(a))
    subprocess.run(a, cwd=cwd, check=True)


def main() -> None:
    pins = json.loads((ROOT / "eval" / "manifest.json").read_text(encoding="utf-8"))
    V.mkdir(exist_ok=True)
    for key, (url, name) in REPOS.items():
        d = V / name
        if not d.exists():
            sh("git", "clone", "--filter=blob:none", url, str(d))
        sh("git", "checkout", "--detach", pins[key], cwd=d)
    dj = V / "django"
    if not dj.exists():
        sh("git", "clone", "--filter=blob:none", "https://github.com/django/django.git", str(dj))
    snap = V / "django-snap"
    if not snap.exists():
        sh("git", "worktree", "add", "--detach", str(snap), pins["django_snapshot"], cwd=dj)


if __name__ == "__main__":
    main()
