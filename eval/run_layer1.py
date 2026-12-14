"""Layer 1: predicting file overlap between PRs from task text. Protocol: eval/PREREG.md.

Usage: python eval/run_layer1.py [--store sqlite|hydradb]
Writes eval/results/layer1_<store>.json and prints a summary table.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import re
import statistics
import sys
import time
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from headsup.codegraph import CodeGraph, extract_identifiers, split_id  # noqa: E402
from headsup.prs import load_prs, primary_labels, secondary_labels, touched_names  # noqa: E402

RRF_K = 60
SEED = 42
BOOT = 10_000


def tokenize(text: str) -> list[str]:
    out: list[str] = []
    for raw in re.findall(r"[A-Za-z0-9_./]+", text):
        low = raw.lower()
        out.append(low)
        parts = re.split(r"[_./]|(?<=[a-z0-9])(?=[A-Z])", raw)
        out.extend(p.lower() for p in parts if p and p.lower() != low)
    return out


def rank_from_scores(cands: list[int], scores: dict[int, float]) -> list[int]:
    return sorted(cands, key=lambda c: (-scores.get(c, 0.0), c))


def rrf(*rankings: list[int]) -> list[int]:
    acc: dict[int, float] = {}
    for r in rankings:
        for i, c in enumerate(r):
            acc[c] = acc.get(c, 0.0) + 1.0 / (RRF_K + i + 1)
    return sorted(acc, key=lambda c: (-acc[c], c))


def metrics(ranked: list[int], pos: set[int]) -> dict[str, float]:
    top5 = ranked[:5]
    hits5 = sum(1 for c in top5 if c in pos)
    mrr = 0.0
    for i, c in enumerate(ranked):
        if c in pos:
            mrr = 1.0 / (i + 1)
            break
    dcg = sum(1.0 / np.log2(i + 2) for i, c in enumerate(ranked[:10]) if c in pos)
    idcg = sum(1.0 / np.log2(i + 2) for i in range(min(10, len(pos))))
    return {
        "recall@5": hits5 / len(pos) if pos else 0.0,
        "precision@5": hits5 / 5,
        "mrr": mrr,
        "ndcg@10": dcg / idcg if idcg else 0.0,
    }


def paired_bootstrap(a: list[float], b: list[float]) -> dict[str, float]:
    rng = random.Random(SEED)
    n = len(a)
    diffs = [x - y for x, y in zip(a, b)]
    means = []
    for _ in range(BOOT):
        s = [diffs[rng.randrange(n)] for _ in range(n)]
        means.append(sum(s) / n)
    means.sort()
    return {
        "mean_diff": sum(diffs) / n,
        "ci95_low": means[int(0.025 * BOOT)],
        "ci95_high": means[int(0.975 * BOOT) - 1],
        "wins": sum(d > 0 for d in diffs),
        "ties": sum(d == 0 for d in diffs),
        "losses": sum(d < 0 for d in diffs),
    }


def chunk_words(text: str, size: int = 300) -> list[str]:
    words = text.split()
    return [" ".join(words[i:i + size]) for i in range(0, max(len(words), 1), size)] or [""]


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="sqlite", choices=["sqlite", "hydradb"])
    ap.add_argument("--tag", default="")
    sys.path.insert(0, str(ROOT / "eval"))
    from l1_repos import REPOS

    ap.add_argument("--dataset", default="django", choices=["django", *REPOS],
                    help="a replication repository: eval/PREREG_L1_PYTEST.md, eval/PREREG_L1_MULTI.md")
    args = ap.parse_args()

    if args.dataset != "django":
        from headsup import prs as prs_mod
        from headsup.prs import load_jsonl_prs

        cfg = REPOS[args.dataset]
        prs_mod.set_layout(cfg["code_prefixes"], cfg["exclude"])
        CodeGraph.set_layout(cfg["path_prefixes"], cfg["module_roots"])
        prs = load_jsonl_prs(ROOT / "data" / f"l1_{args.dataset}" / "prs.jsonl")
        labels = primary_labels(prs)
        labels2 = {n: set() for n in prs}  # no STALE validation exists outside Django
    else:
        prs = load_prs()
        labels = primary_labels(prs)
        labels2 = secondary_labels(prs)
    nums = sorted(prs)
    report: dict = {"store": args.store, "dataset": args.dataset, "n_queries": len(nums), "arms": {}, "notes": {}}

    # popularity: query independent
    pop = {n: len(labels[n]) for n in nums}

    # bm25
    tok_docs = {n: tokenize(prs[n].doc) for n in nums}

    # dense
    from fastembed import TextEmbedding

    model = TextEmbedding("BAAI/bge-small-en-v1.5")
    chunk_owner: list[int] = []
    chunks: list[str] = []
    for n in nums:
        for c in chunk_words(prs[n].doc):
            chunks.append(c)
            chunk_owner.append(n)
    t0 = time.perf_counter()
    C = np.array(list(model.passage_embed(chunks, batch_size=32)))
    Q = np.array(list(model.query_embed([prs[n].query for n in nums])))
    report["notes"]["dense_embed_seconds"] = round(time.perf_counter() - t0, 1)
    C /= np.linalg.norm(C, axis=1, keepdims=True)
    Q /= np.linalg.norm(Q, axis=1, keepdims=True)
    sims = Q @ C.T
    qindex = {n: i for i, n in enumerate(nums)}

    # graph
    from headsup.store import open_graph

    graph = (open_graph(args.store, namespace=f"l1_{args.dataset}", sqlite_file=f"l1_{args.dataset}.sqlite")
             if args.dataset != "django" else open_graph(args.store))
    cg = CodeGraph(graph)
    await cg.load()
    touched = {n: cg.touched_entities(touched_names(prs[n].patch)) for n in nums}
    unmapped_hunk_files = sum(1 for n in nums for p, ids in touched[n].items() if len(ids) <= 1)
    report["notes"]["candidate_files_with_no_named_entity"] = unmapped_hunk_files
    report["notes"]["candidate_files_total"] = sum(len(touched[n]) for n in nums)

    per_arm: dict[str, list[dict]] = {}
    latency: dict[str, list[float]] = {}
    seed_stats = {"queries_with_no_seed": 0, "unresolved_identifiers": 0, "seed_sources": {}}
    strata = {}

    def record(arm: str, q: int, ranked: list[int], secs: float) -> None:
        m = metrics(ranked, labels[q])
        m2 = metrics(ranked, labels2[q])
        m["stale_recall@5"] = m2["recall@5"]
        per_arm.setdefault(arm, []).append(m)
        latency.setdefault(arm, []).append(secs)

    for q in nums:
        cands = [c for c in nums if c != q]
        qtext = prs[q].query
        strata[q] = {
            "has_body": prs[q].has_body,
            "mentions_code": bool(extract_identifiers(qtext)),
            "n_pos": len(labels[q]),
        }

        t = time.perf_counter()
        r_pop = rank_from_scores(cands, pop)
        record("popularity", q, r_pop, time.perf_counter() - t)

        t = time.perf_counter()
        bm = BM25Okapi([tok_docs[c] for c in cands])
        s = bm.get_scores(tokenize(qtext))
        r_bm25 = rank_from_scores(cands, dict(zip(cands, s)))
        record("bm25", q, r_bm25, time.perf_counter() - t)

        t = time.perf_counter()
        row = sims[qindex[q]]
        best: dict[int, float] = {}
        for j, owner in enumerate(chunk_owner):
            if owner != q and row[j] > best.get(owner, -9):
                best[owner] = float(row[j])
        r_dense = rank_from_scores(cands, best)
        record("dense", q, r_dense, time.perf_counter() - t)

        r_hybrid = rrf(r_bm25, r_dense)
        record("hybrid", q, r_hybrid, 0.0)

        t = time.perf_counter()
        idents = [i.lower() for i in extract_identifiers(qtext)]
        gs = {c: float(sum(1 for i in idents if i in prs[c].patch.lower())) for c in cands}
        record("grep", q, rank_from_scores(cands, gs), time.perf_counter() - t)

        t = time.perf_counter()
        seeds = await cg.seeds(qtext)
        seed_ids = sorted(seeds.ids)
        if not seed_ids:
            seed_stats["queries_with_no_seed"] += 1
        seed_stats["unresolved_identifiers"] += len(seeds.unresolved)
        for how in seeds.ids.values():
            seed_stats["seed_sources"][how] = seed_stats["seed_sources"].get(how, 0) + 1
        seed_files = {split_id(i)[1] for i in seed_ids}
        t_seed = time.perf_counter() - t

        t = time.perf_counter()
        dist = await cg.walk(seed_ids, traverse=True)
        g_scores = {c: cg.score(touched[c], dist, seed_files) for c in cands}
        r_graph = rank_from_scores(cands, g_scores)
        record("graph", q, r_graph, t_seed + time.perf_counter() - t)

        t = time.perf_counter()
        dist0 = await cg.walk(seed_ids, traverse=False)
        g0 = {c: cg.score(touched[c], dist0, seed_files) for c in cands}
        r_graph0 = rank_from_scores(cands, g0)
        record("graph_control", q, r_graph0, t_seed + time.perf_counter() - t)

        record("headsup", q, rrf(r_hybrid, r_graph), 0.0)
        # v2 candidates (eval/PREREG_L1_MULTI.md): fusions of existing arms, selected on dev repositories only
        record("v2_pop", q, rrf(r_hybrid, r_graph, r_pop), 0.0)
        record("v2_flat", q, rrf(r_bm25, r_dense, r_graph), 0.0)
        record("v2_flatpop", q, rrf(r_bm25, r_dense, r_graph, r_pop), 0.0)
        # follow-up ablation (eval/PREREG_L1_MULTI.md): v2_flat with the graph walk turned off (seeds only)
        record("v2_flat_control", q, rrf(r_bm25, r_dense, r_graph0), 0.0)
        record("headsup_control", q, rrf(r_hybrid, r_graph0), 0.0)

        oracle = sorted(cands, key=lambda c: (c not in labels[q], c))
        record("oracle", q, oracle, 0.0)

    await graph.close()

    for arm, rows in per_arm.items():
        agg = {k: round(statistics.mean(r[k] for r in rows), 4) for k in rows[0]}
        lat = sorted(latency[arm])
        agg["p50_ms"] = round(1000 * lat[len(lat) // 2], 1)
        agg["p95_ms"] = round(1000 * lat[int(0.95 * len(lat)) - 1], 1)
        for name, pred in (
            ("body", lambda q: strata[q]["has_body"]),
            ("title_only", lambda q: not strata[q]["has_body"]),
            ("mentions_code", lambda q: strata[q]["mentions_code"]),
            ("no_code_mention", lambda q: not strata[q]["mentions_code"]),
        ):
            vals = [r["recall@5"] for q, r in zip(nums, rows) if pred(q)]
            agg[f"recall@5[{name}]"] = round(statistics.mean(vals), 4) if vals else None
        report["arms"][arm] = agg

    def col(arm: str, k: str = "recall@5") -> list[float]:
        return [r[k] for r in per_arm[arm]]

    report["comparisons"] = {
        "headsup_vs_hybrid": paired_bootstrap(col("headsup"), col("hybrid")),
        "headsup_vs_headsup_control": paired_bootstrap(col("headsup"), col("headsup_control")),
        "graph_vs_graph_control": paired_bootstrap(col("graph"), col("graph_control")),
        "graph_vs_bm25": paired_bootstrap(col("graph"), col("bm25")),
    }
    report["seeds"] = seed_stats
    report["strata_counts"] = {
        "body": sum(v["has_body"] for v in strata.values()),
        "mentions_code": sum(v["mentions_code"] for v in strata.values()),
    }
    out = ROOT / "eval" / "results"
    out.mkdir(parents=True, exist_ok=True)
    tag = f"layer1{'' if args.dataset == 'django' else '_' + args.dataset}_{args.store}{'_' + args.tag if args.tag else ''}"
    (out / f"{tag}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out / f"{tag}_per_query.json").write_text(
        json.dumps({arm: dict(zip(map(str, nums), rows)) for arm, rows in per_arm.items()}), encoding="utf-8"
    )

    print(f"{'arm':18} {'R@5':>7} {'P@5':>7} {'MRR':>7} {'nDCG10':>7} {'STALE R@5':>9} {'p50ms':>7}")
    for arm, a in report["arms"].items():
        print(f"{arm:18} {a['recall@5']:7.3f} {a['precision@5']:7.3f} {a['mrr']:7.3f} {a['ndcg@10']:7.3f} {a['stale_recall@5']:9.3f} {a['p50_ms']:7.1f}")
    print(json.dumps(report["comparisons"], indent=1))
    print(json.dumps(report["seeds"]), json.dumps(report["notes"]))


if __name__ == "__main__":
    asyncio.run(main())
