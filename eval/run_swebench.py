"""Layer 3: SWE-bench Lite (django, official test split), issue text -> file to fix. Protocol: PREREG_SWEBENCH.md

  python eval/run_swebench.py run [--store sqlite|hydradb] [--limit N]   # resumable
  python eval/run_swebench.py report [--store ...]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from run_layer1 import chunk_words, paired_bootstrap, rank_from_scores, rrf, tokenize  # noqa: E402

from headsup.codegraph import CodeGraph, split_id  # noqa: E402
from headsup.store import open_graph  # noqa: E402

DJANGO = ROOT / "vendor" / "django"
WT = ROOT / "vendor" / "swe-wt"
DATA = ROOT / "data" / "swebench" / "data" / "test-00000-of-00001.parquet"
OUT = ROOT / "eval" / "results"
IGNORE = ["tests/", "docs/", "scripts/", "js_tests/", "extras/", "setup.py"]
ARMS = ["bm25", "dense", "hybrid", "graph", "graph_control", "headsup", "headsup_control"]


def instances() -> list[dict]:
    import pyarrow.parquet as pq

    rows = [r for r in pq.read_table(DATA).to_pylist() if r["repo"] == "django/django"]
    for r in rows:
        r["gold"] = sorted(set(re.findall(r"^diff --git a/(\S+)", r["patch"], re.M)))
    return sorted(rows, key=lambda r: (r["created_at"], r["instance_id"]))


def is_candidate(path: str) -> bool:
    if not (path.startswith("django/") and path.endswith(".py")):
        return False
    return not any(seg in path for seg in ("/tests/", "/js_tests/")) and not path.startswith("django/tests/")


def checkout(sha: str) -> dict[str, str]:
    if not WT.exists():
        subprocess.run(["git", "worktree", "add", "--detach", str(WT), sha], cwd=DJANGO, check=True,
                       capture_output=True)
    subprocess.run(["git", "checkout", "-f", "--detach", sha], cwd=WT, check=True, capture_output=True)
    out = subprocess.run(["git", "ls-tree", "-r", "HEAD", "django"], cwd=WT, check=True, capture_output=True,
                         text=True).stdout
    files = {}
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        if is_candidate(path):
            files[path] = meta.split()[2]
    return files


class Dense:
    def __init__(self):
        import numpy as np
        from fastembed import TextEmbedding

        self.np = np
        self.model = TextEmbedding("BAAI/bge-small-en-v1.5")
        self.cache: dict[str, object] = {}  # blob sha -> chunk matrix

    def file_scores(self, files: dict[str, str], query: str) -> dict[str, float]:
        np = self.np
        todo = [(p, b) for p, b in files.items() if b not in self.cache]
        if todo:
            texts, owners = [], []
            for p, b in todo:
                text = (WT / p).read_text(encoding="utf-8", errors="replace")
                for ch in chunk_words(text):
                    texts.append(f"{p}\n{ch}")
                    owners.append(b)
            vecs = np.array(list(self.model.passage_embed(texts, batch_size=64)))
            vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
            by: dict[str, list] = {}
            for o, v in zip(owners, vecs):
                by.setdefault(o, []).append(v)
            for o, vs in by.items():
                self.cache[o] = np.array(vs)
        q = np.array(list(self.model.query_embed([query[:2000]])))[0]
        q /= np.linalg.norm(q)
        return {p: float((self.cache[b] @ q).max()) for p, b in files.items()}


def graph_file_scores(cg: CodeGraph, dist: dict[str, int], seed_files: set[str], files: set[str]) -> dict[str, float]:
    sc: dict[str, float] = {}
    for eid, d in dist.items():
        path = split_id(eid)[1]
        if path in files and not eid.startswith("file:"):
            sc[path] = sc.get(path, 0.0) + 1.0 / (1 + d)
    for f in seed_files:
        if f in files:
            sc[f] = sc.get(f, 0.0) + 0.5
    return sc


def full_rank(scores: dict[str, float], files: list[str]) -> list[str]:
    scored = [f for f in files if scores.get(f, 0.0) > 0]
    rest = sorted(f for f in files if scores.get(f, 0.0) <= 0)
    return sorted(scored, key=lambda f: (-scores[f], f)) + rest


async def run(store: str, limit: int | None) -> None:
    from rank_bm25 import BM25Okapi

    OUT.mkdir(parents=True, exist_ok=True)
    res_path = OUT / f"swebench_{store}_per_instance.jsonl"
    done = set()
    if res_path.exists():
        done = {json.loads(l)["instance_id"] for l in res_path.read_text(encoding="utf-8").splitlines() if l.strip()}
    insts = instances()
    if limit:
        insts = insts[:limit]
    dense = Dense()
    g = open_graph(store, namespace="swebench", sqlite_file="swebench.sqlite")
    try:
        for n, inst in enumerate(insts, 1):
            if inst["instance_id"] in done:
                continue
            t0 = time.perf_counter()
            blobs = checkout(inst["base_commit"])
            t_idx = time.perf_counter()
            rep = await g.code.index(str(WT), languages=["python"], ignore=IGNORE, limits={"files": 3000})
            index_s = time.perf_counter() - t_idx
            changed = sum(1 for f in rep.files if f.status in ("added", "updated", "removed"))
            files = sorted(blobs)
            fset = set(files)
            text = inst["problem_statement"]

            t = time.perf_counter()
            docs = [tokenize(p + "\n" + (WT / p).read_text(encoding="utf-8", errors="replace")) for p in files]
            bm = BM25Okapi(docs)
            s_bm = dict(zip(files, bm.get_scores(tokenize(text))))
            r_bm = rank_from_scores(files, s_bm)
            t_bm = time.perf_counter() - t
            t = time.perf_counter()
            r_de = rank_from_scores(files, dense.file_scores(blobs, text))
            t_de = time.perf_counter() - t
            r_hy = rrf(r_bm, r_de)

            t = time.perf_counter()
            cg = CodeGraph(g)
            await cg.load()
            t_load = time.perf_counter() - t
            t = time.perf_counter()
            seeds = await cg.seeds(text, prose_names=True)
            sids = sorted(seeds.ids)
            seed_files = {split_id(i)[1] for i in sids}
            d_walk = await cg.walk(sids, traverse=True)
            d_ctrl = await cg.walk(sids, traverse=False)
            r_gr = full_rank(graph_file_scores(cg, d_walk, seed_files, fset), files)
            r_gc = full_rank(graph_file_scores(cg, d_ctrl, seed_files, fset), files)
            t_gr = time.perf_counter() - t
            ranks = {"bm25": r_bm, "dense": r_de, "hybrid": r_hy, "graph": r_gr, "graph_control": r_gc,
                     "headsup": rrf(r_hy, r_gr), "headsup_control": rrf(r_hy, r_gc)}
            gold = [f for f in inst["gold"] if f in fset]
            row = {
                "instance_id": inst["instance_id"], "base_commit": inst["base_commit"], "gold": inst["gold"],
                "gold_in_corpus": bool(gold),
                "rank": {a: (min(r.index(f) for f in gold) + 1 if gold else None) for a, r in ranks.items()},
                "top5": {a: r[:5] for a, r in ranks.items()},
                "seeds": len(sids), "seed_sources": {s: sum(1 for v in seeds.ids.values() if v == s)
                                                     for s in set(seeds.ids.values())},
                "unresolved": len(seeds.unresolved), "files": len(files), "changed_files": changed,
                "seconds": {"index": round(index_s, 2), "bm25": round(t_bm, 3), "dense": round(t_de, 3),
                            "graph_load": round(t_load, 2), "graph_query": round(t_gr, 3),
                            "total": round(time.perf_counter() - t0, 1)},
            }
            with res_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            print(f"{n}/{len(insts)} {inst['instance_id']} gold@hybrid={row['rank']['hybrid']} "
                  f"@headsup={row['rank']['headsup']} @graph={row['rank']['graph']} "
                  f"idx={index_s:.0f}s changed={changed}", flush=True)
    finally:
        await g.close()


def report(store: str) -> None:
    rows = [json.loads(l) for l in (OUT / f"swebench_{store}_per_instance.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    n = len(rows)

    def acc(a: str, k: int) -> list[float]:
        return [1.0 if r["rank"][a] is not None and r["rank"][a] <= k else 0.0 for r in rows]

    def mrr(a: str) -> list[float]:
        return [1.0 / r["rank"][a] if r["rank"][a] else 0.0 for r in rows]

    summary = {"store": store, "n": n, "gold_missing": sum(not r["gold_in_corpus"] for r in rows), "arms": {}}
    print(f"n={n}  gold file missing from corpus: {summary['gold_missing']}")
    print(f"{'arm':16} {'Acc@1':>6} {'Acc@3':>6} {'Acc@5':>6} {'Acc@10':>6} {'MRR':>6}")
    for a in ARMS:
        m = {f"acc@{k}": sum(acc(a, k)) / n for k in (1, 3, 5, 10)}
        m["mrr"] = sum(mrr(a)) / n
        summary["arms"][a] = m
        print(f"{a:16} {m['acc@1']:6.3f} {m['acc@3']:6.3f} {m['acc@5']:6.3f} {m['acc@10']:6.3f} {m['mrr']:6.3f}")
    comps = {}
    for x, y in (("headsup", "hybrid"), ("graph", "hybrid"), ("headsup", "headsup_control"), ("graph", "graph_control")):
        for k in (1, 5):
            comps[f"{x}_vs_{y}_acc@{k}"] = paired_bootstrap(acc(x, k), acc(y, k))
        comps[f"{x}_vs_{y}_mrr"] = paired_bootstrap(mrr(x), mrr(y))
    summary["comparisons"] = comps
    secs = {k: sorted(r["seconds"][k] for r in rows) for k in ("index", "bm25", "dense", "graph_query")}
    summary["median_seconds"] = {k: v[len(v) // 2] for k, v in secs.items()}
    summary["llm_calls_per_question"] = 0
    print(json.dumps({k: {kk: round(vv, 3) if isinstance(vv, float) else vv for kk, vv in v.items()}
                      for k, v in comps.items() if k.endswith("acc@5") or k.endswith("acc@1")}, indent=1))
    print("median seconds", summary["median_seconds"])
    (OUT / f"swebench_{store}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "report"])
    ap.add_argument("--store", default="sqlite", choices=["sqlite", "hydradb"])
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    if a.cmd == "run":
        asyncio.run(run(a.store, a.limit))
    else:
        report(a.store)
