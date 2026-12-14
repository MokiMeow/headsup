"""Fill data/emb_cache on the GPU for every file version Layer 4 will need (no other effect).

  .venv-gpu\\Scripts\\python.exe eval/gpu_embed.py [--split lite|dev|both]

Runs in its own venv (fastembed-gpu) so the CPU build is not disturbed. Keys, unit layout and texts are
computed exactly as eval/build_contexts.py (Corpus.load) computes them, so the build simply loads these
files. Same model (BAAI/bge-small-en-v1.5), same fastembed version, CUDA instead of CPU: vectors agree to
float rounding.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from astunits import render, units  # noqa: E402

DJANGO = ROOT / "vendor" / "django"
DATA = ROOT / "data" / "swebench" / "data" / "test-00000-of-00001.parquet"
DEV_DATA = ROOT / "data" / "swebench_full"
CACHE = ROOT / "data" / "emb_cache"
WT = ROOT / "vendor" / "gpu-wt"


def is_candidate(path: str) -> bool:  # same rule as eval/run_swebench.py
    if not (path.startswith("django/") and path.endswith(".py")):
        return False
    return not any(seg in path for seg in ("/tests/", "/js_tests/")) and not path.startswith("django/tests/")


def commits(split: str) -> list[str]:
    import pyarrow.parquet as pq
    import re

    lite = [r for r in pq.read_table(DATA).to_pylist() if r["repo"] == "django/django"]
    if split == "lite":
        rows = lite
    else:
        ids = {r["instance_id"] for r in lite}
        full = []
        for f in sorted(DEV_DATA.rglob("test-*.parquet")):
            full += [r for r in pq.read_table(f).to_pylist() if r["repo"] == "django/django"]
        pool = sorted((r for r in full if r["instance_id"] not in ids
                       and len(set(re.findall(r"^diff --git a/(\S+)", r["patch"], re.M))) == 1),
                      key=lambda r: r["instance_id"])
        k = max(1, len(pool) // 40)
        rows = pool[::k][:40]
    rows.sort(key=lambda r: (r["created_at"], r["instance_id"]))
    return [r["base_commit"] for r in rows]


REPO = {"src": DJANGO, "wt": WT, "cand": None}


def checkout(sha: str) -> dict[str, str]:
    WT, DJANGO = REPO["wt"], REPO["src"]
    cand = REPO["cand"] or is_candidate
    if not WT.exists():
        subprocess.run(["git", "worktree", "add", "--detach", str(WT), sha], cwd=DJANGO, check=True,
                       capture_output=True)
    for attempt in range(4):
        r = subprocess.run(["git", "checkout", "-f", "--detach", sha], cwd=WT, capture_output=True, text=True)
        if r.returncode == 0:
            break
        time.sleep(5 * (attempt + 1))
    else:
        raise RuntimeError(r.stderr[-300:])
    out = subprocess.run(["git", "ls-tree", "-r", "HEAD"], cwd=WT, check=True, capture_output=True,
                         text=True).stdout
    files = {}
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        if cand(path):
            files[path] = meta.split()[2]
    return files


def main(split: str) -> None:
    import numpy as np
    import onnxruntime as ort
    from fastembed import TextEmbedding

    if hasattr(ort, "preload_dlls"):
        ort.preload_dlls()
    model = TextEmbedding("BAAI/bge-small-en-v1.5", providers=["CUDAExecutionProvider"])
    CACHE.mkdir(parents=True, exist_ok=True)
    shas = []
    if split == "sgloc":
        import json as _j
        REPO.update(src=ROOT / "vendor" / "selfgraph-src", wt=ROOT / "vendor" / "gpu-wt-sg",
                    cand=lambda p: p.startswith("src/selfgraph/") and p.endswith(".py"))
        rows = [_j.loads(l) for l in (ROOT / "data" / "sgloc" / "instances.jsonl").read_text(encoding="utf-8").splitlines()]
        shas = [r["base_commit"] for r in sorted(rows, key=lambda r: (r["created_at"], r["instance_id"]))]
    for s in ([] if split == "sgloc" else (["lite", "dev"] if split == "both" else [split])):
        shas += list(reversed(commits(s)))  # newest first: the CPU build works oldest first
    seen: set[str] = set()
    t0, done = time.perf_counter(), 0
    for n, sha in enumerate(shas, 1):
        files = checkout(sha)
        todo = []
        for path, blob in sorted(files.items()):
            if blob in seen:
                continue
            seen.add(blob)
            text = (REPO["wt"] / path).read_text(encoding="utf-8", errors="replace")
            lines = text.splitlines()
            us = [u for u in units(path, text) if u.b >= u.a]
            texts = [render(u, lines) for u in us]
            if not texts:
                continue
            key = hashlib.sha1((blob + "\n" + "|".join(t[:200] for t in texts)).encode()).hexdigest()
            if not (CACHE / f"{key}.npy").exists():
                todo.append((key, texts))
        if todo:
            flat = [t for _, ts in todo for t in ts]
            m = np.array(list(model.passage_embed(flat, batch_size=128)), dtype="float32")
            m /= np.linalg.norm(m, axis=1, keepdims=True)
            i = 0
            for key, ts in todo:
                part = m[i:i + len(ts)]
                i += len(ts)
                cf = CACHE / f"{key}.npy"
                if not cf.exists():
                    tmp = cf.with_suffix(f".{os.getpid()}.tmp.npy")
                    np.save(tmp, part)
                    os.replace(tmp, cf)
            done += len(flat)
        el = time.perf_counter() - t0
        print(f"{n}/{len(shas)} {sha[:10]} new files {len(todo)} units so far {done} "
              f"({done / max(el, 1e-9):.0f}/s) {el:.0f}s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="both", choices=["lite", "dev", "both", "sgloc"])
    main(ap.parse_args().split)
