"""Bake the data the Change Radar UI shows offline, from saved results only (no LLM, no network).

  python scripts/export_ui_data.py

Writes ui/data/cceval.json (every CrossCodeEval task where HeadsUp and the official vector RAG disagree on
exact match: all 50 wins and all 12 losses, never a hand-picked subset) and ui/data/live.json (the read-only
run on hydra-db/selfgraph's open pull requests).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from cceval_ctx import DATA, load_tasks  # noqa: E402
from run_cceval import first_line, score  # noqa: E402

OUT = ROOT / "ui" / "data"


def tail(text: str, n: int) -> list[str]:
    return text.splitlines()[-n:]


def head_lines(text: str, n: int) -> list[str]:
    return [ln for ln in text.splitlines() if ln.strip()][:n]


def main() -> None:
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
            "target": ctx["info"].get("target", ""), "budget": ctx["budget"],
        })
    out = {"summary": {k: res["arms"][k] for k in res["arms"]}, "test": res["tests"]["headsup vs vector"],
           "sensitivity": res.get("sensitivity", {}), "n_tasks": len(ids), "cases": cases}
    (OUT / "cceval.json").write_text(json.dumps(out, indent=0), encoding="utf-8")
    live = json.loads((ROOT / "docs" / "live" / "hydra-db-selfgraph.json").read_text(encoding="utf-8"))
    (OUT / "live.json").write_text(json.dumps(live, indent=0), encoding="utf-8")
    print(f"cceval cases {len(cases)} (wins {sum(c['outcome'] == 'win' for c in cases)}, "
          f"losses {sum(c['outcome'] == 'loss' for c in cases)}); live pairs {len(live['collisions'])}")


if __name__ == "__main__":
    main()
