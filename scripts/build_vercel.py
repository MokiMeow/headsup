"""Assemble the Vercel deployment: the static site plus the live engine as a Python function.

    python scripts/build_vercel.py            # writes dist/vercel/
    cd dist/vercel && vercel deploy --prod    # site + /api/status, /api/brief, /api/results

Needs data/headsup.sqlite (make index) and its startup snapshot under data/cache/ (built by the first
`python -m headsup.web` or `python -m headsup.web --prepare`). The graph is gzipped because the free plan caps
each uploaded file at 100 MB; the function unpacks it to /tmp on a cold start.
"""
from __future__ import annotations

import gzip
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT = ROOT / "dist" / "vercel"
SITE_SKIP = {"__pycache__"}


def snapshot_file() -> Path:
    from headsup.snapshot import _path  # the same cache name the engine looks up

    class G:  # only .namespace is read
        namespace = "django"

    p = _path(G(), "sqlite:headsup.sqlite")
    if not p.exists():
        raise SystemExit(f"missing startup snapshot {p}: run python -m headsup.web --prepare first")
    return p


def main() -> None:
    db = ROOT / "data" / "headsup.sqlite"
    if not db.exists():
        raise SystemExit("missing data/headsup.sqlite: run make index first")
    snap = snapshot_file()
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "ui", OUT, ignore=shutil.ignore_patterns(*SITE_SKIP))
    shutil.copytree(ROOT / "deploy" / "vercel", OUT, dirs_exist_ok=True)
    lib = OUT / "api" / "_lib"
    shutil.copytree(ROOT / "headsup", lib / "headsup", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "eval" / "results", lib / "eval" / "results")
    (lib / "data" / "cache").mkdir(parents=True)
    shutil.copy2(snap, lib / "data" / "cache" / snap.name)
    with open(db, "rb") as src, gzip.open(lib / "data" / "headsup.sqlite.gz", "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst, 1 << 20)
    big = [p for p in OUT.rglob("*") if p.is_file() and p.stat().st_size > 100 * 1024 * 1024]
    if big:
        raise SystemExit(f"files over Vercel's 100 MB limit: {big}")
    total = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"wrote {OUT} ({total / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
