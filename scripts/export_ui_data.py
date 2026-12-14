"""Bake the data the Change Radar UI shows offline, from saved results only (no LLM, no network).

  python scripts/export_ui_data.py

Writes ui/data/cceval.json (every CrossCodeEval task where HeadsUp and the official vector RAG disagree on
exact match: all 50 wins and all 12 losses, never a hand-picked subset) and ui/data/live.json (the read-only
run on hydra-db/selfgraph's open pull requests).
"""
from __future__ import annotations

import json
import random
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))

OUT = ROOT / "ui" / "data"


def tail(text: str, n: int) -> list[str]:
    return text.splitlines()[-n:]


def head_lines(text: str, n: int) -> list[str]:
    return [ln for ln in text.splitlines() if ln.strip()][:n]


def paired_bootstrap(a: list[float], b: list[float], boot: int = 10000, seed: int = 42) -> dict:
    """Same procedure as eval/run_layer1.py (seed 42, 10,000 resamples)."""
    rng = random.Random(seed)
    n = len(a)
    diffs = [x - y for x, y in zip(a, b)]
    means = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(boot))
    return {"diff": sum(diffs) / n, "ci": [means[int(0.025 * boot)], means[int(0.975 * boot) - 1]],
            "wins": sum(d > 0 for d in diffs), "losses": sum(d < 0 for d in diffs)}


# Published CrossCodeEval Python exact-match gains of structure-aware retrieval over each paper's own text-search
# baseline. Not rerun here; different models. Sources: arXiv 2509.25257 (RANGER, Table 3) and 2408.03910 (CodexGraph).
PUBLISHED = [
    {"label": "CodexGraph, GPT-4o", "gain": 6.7, "source": "arXiv 2408.03910"},
    {"label": "RANGER, CodeLlama-7B", "gain": 6.8, "source": "arXiv 2509.25257"},
    {"label": "RANGER, DeepSeek-Coder-7B", "gain": 7.7, "source": "arXiv 2509.25257"},
    {"label": "RANGER, StarCoder-7B", "gain": 8.5, "source": "arXiv 2509.25257"},
]


def l4_facts() -> dict | None:
    """Layer 4 control (SWE-bench Lite, Django). Marked partial until all 114 instances are scored."""
    p = ROOT / "eval/results/layer4_lite_sqlite.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    keep = ("file@1", "fn_recall@5", "median_input_tokens", "median_seconds")
    return {"n": d["n"], "total": 114, "arms": {a: {k: d["arms"][a][k] for k in keep} for a in d["arms"]}}


REPLICATIONS = [("pytest", "layer1_pytest_sqlite_v2dev_per_query.json", "dev"),
                ("black", "layer1_black_sqlite_heldout_per_query.json", "held-out"),
                ("pydantic", "layer1_pydantic_sqlite_heldout_per_query.json", "held-out"),
                ("sentry", "layer1_sentry_sqlite_heldout_per_query.json", "held-out")]


def replication_facts() -> list[dict]:
    """HeadsUp v1 and v2 vs hybrid on each extra repository (eval/PREREG_L1_PYTEST.md, eval/PREREG_L1_MULTI.md)."""
    out = []
    for repo, f, role in REPLICATIONS:
        p = ROOT / "eval" / "results" / f
        if not p.exists():
            continue
        pq = json.loads(p.read_text(encoding="utf-8"))
        qs = sorted(pq["hybrid"])
        row = {"repo": repo, "role": role, "n": len(qs)}
        for arm in ("headsup", "v2_flat"):
            row[arm] = {m: paired_bootstrap([pq[arm][q][m] for q in qs], [pq["hybrid"][q][m] for q in qs])
                        for m in ("recall@5", "precision@5", "ndcg@10")}
        out.append(row)
    return out


def speed_facts() -> dict:
    b = json.loads((ROOT / "eval/results/briefing_speed_sqlite.json").read_text(encoding="utf-8"))
    st = json.loads((ROOT / "eval/results/startup_sqlite.json").read_text(encoding="utf-8"))
    c = {x["config"]: x for x in b["configs"]}
    return {"brief_before_ms": c["original"]["median_ms"], "brief_after_ms": c["+fast_scan"]["median_ms"],
            "brief_speedup": c["+fast_scan"]["speedup_vs_original"], "identical": c["+fast_scan"]["briefings_identical_to_original"],
            "cold_before_s": st["cli_cold_cache_s"], "cold_after_s": st["cli_warm_cache_median_s"], "tasks": st["tasks"]}


def facts(res: dict, live: dict) -> dict:
    """Every number the UI prints, derived from committed result files. tests/test_ui_facts.py recomputes it."""
    ctx = [json.loads(f.read_text(encoding="utf-8"))["seconds"] for f in (ROOT / "eval/layer6/ctx_test").glob("*.json")]
    ret = sorted(c["retrieve"] for c in ctx)
    idx = sorted(c["index"] for c in ctx)
    l1 = json.loads((ROOT / "eval/results/layer1_sqlite.json").read_text(encoding="utf-8"))
    pq = json.loads((ROOT / "eval/results/layer1_sqlite_per_query.json").read_text(encoding="utf-8"))
    l1h = json.loads((ROOT / "eval/results/layer1_hydradb_v2fix.json").read_text(encoding="utf-8"))
    qs = sorted(pq["headsup"])
    l1_tests = {m: paired_bootstrap([pq["headsup"][q][m] for q in qs], [pq["hybrid"][q][m] for q in qs])
                for m in ("recall@5", "precision@5", "ndcg@10")}
    l2 = json.loads((ROOT / "eval/layer2/summary.json").read_text(encoding="utf-8"))
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "tests"],
                         cwd=ROOT, capture_output=True, text=True).stdout
    n_tests = sum("::" in ln for ln in out.splitlines())
    return {
        "l6": {"n": res["n_tasks"], "arms": res["arms"], "tests": res["tests"], "sensitivity": res.get("sensitivity", {}),
               "rows": sum(a["n"] for a in res["arms"].values()),
               "retrieve_ms": {"median": round(statistics.median(ret) * 1000, 1), "p95": round(ret[int(0.95 * len(ret))] * 1000, 1)},
               "index_s": {"median": round(statistics.median(idx), 2)}},
        "l1": {"n": l1["n_queries"], "arms": {k: l1["arms"][k] for k in ("bm25", "dense", "hybrid", "headsup")},
               "tests": l1_tests, "hydradb_headsup": l1h["arms"]["headsup"]},
        "l2": l2,
        "live": {"repo": live["repo"], "open_prs": live["open_prs"], "pairs": len(live["collisions"]),
                 "hidden": live["hidden_collisions"], "review": live.get("review")},
        "l4": l4_facts(),
        "replications": replication_facts(),
        "speed": speed_facts(),
        "published": PUBLISHED,
        "unit_tests": n_tests,
    }


def main() -> None:
    from cceval_ctx import DATA, load_tasks  # needs tiktoken and SelfGraph; facts() and tests do not
    from run_cceval import first_line, score

    OUT.mkdir(parents=True, exist_ok=True)
    tasks = load_tasks()
    ids = json.loads((DATA / "test400.json").read_text(encoding="utf-8"))
    rows = {}
    for line in (ROOT / "eval" / "layer6" / "runs_test.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        rows.setdefault((r["task_id"], r["arm"]), r)
    res = json.loads((ROOT / "eval" / "results" / "layer6_cceval.json").read_text(encoding="utf-8"))
    cases = []
    for tid in ids:
        if (tid, "headsup") not in rows or (tid, "vector") not in rows:
            continue
        t = tasks[tid]
        pred = {a: first_line(((rows[(tid, a)].get("answer") or {}).get("completion", ""))).strip()
                for a in ("vector", "headsup", "none") if (tid, a) in rows}
        em = {a: score(p, t["groundtruth"])["em"] for a, p in pred.items()}
        if em["headsup"] == em["vector"]:
            continue
        ctx = json.loads((ROOT / "eval" / "layer6" / "ctx_test" / (tid.replace("/", "__") + ".json"))
                         .read_text(encoding="utf-8"))
        graph_part = ctx["headsup"].split("# Here are some relevant code fragments from other files of the repo:")[-1]
        cases.append({
            "task_id": tid, "repo": t["meta"]["repository"], "file": t["meta"]["file"],
            "outcome": "win" if em["headsup"] > em["vector"] else "loss",
            "prompt_tail": tail(t["prompt"], 14), "groundtruth": t["groundtruth"].strip(), "pred": pred, "em": em,
            "vector_ctx": head_lines(t["vector"].split("repo:", 1)[-1], 28),
            "graph_ctx": head_lines(graph_part, 28), "receiver": ctx["info"].get("receiver", ""),
            "target": ctx["info"].get("target", ""), "budget": ctx["budget"], "graph_tokens": ctx.get("graph_tokens", 0),
            "featured": tid == "project_cc_python/2236",
            "same_context": ctx.get("graph_tokens", 0) <= 14,
        })
    out = {"summary": {k: res["arms"][k] for k in res["arms"]}, "test": res["tests"]["headsup vs vector"],
           "sensitivity": res.get("sensitivity", {}), "n_tasks": len(ids), "cases": cases}
    (OUT / "cceval.json").write_text(json.dumps(out, indent=0), encoding="utf-8")
    live = json.loads((ROOT / "docs" / "live" / "hydra-db-selfgraph.json").read_text(encoding="utf-8"))
    (OUT / "live.json").write_text(json.dumps(live, indent=0), encoding="utf-8")
    (OUT / "facts.json").write_text(json.dumps(facts(res, live), indent=1), encoding="utf-8")
    print(f"cceval cases {len(cases)} (wins {sum(c['outcome'] == 'win' for c in cases)}, "
          f"losses {sum(c['outcome'] == 'loss' for c in cases)}); live pairs {len(live['collisions'])}")


if __name__ == "__main__":
    main()
