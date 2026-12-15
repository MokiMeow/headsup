"""Layer 6 runner and report (eval/PREREG_CCEVAL.md).

  python eval/run_cceval.py run [--arms vector,headsup] [--workers 6]
  python eval/run_cceval.py report

Same model, isolation and failure policy as Layers 4 and 5. Appends to eval/layer6/runs_test.jsonl; a task/arm
pair that already has a final row is skipped, so the run can be resumed.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from cceval_ctx import DATA, IDENT, SKIP, load_tasks  # noqa: E402
import run_layer4 as L4  # noqa: E402  (codex flags, disabled features, allowed stream items)

OUT = ROOT / "eval" / "layer6"
RUNS = OUT / "runs_test.jsonl"
RESULT_NAME = "layer6_cceval.json"
SCHEMA_FILE = OUT / "schema.json"
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["completion"],
          "properties": {"completion": {"type": "string"}}}
ARMS = ["vector", "headsup", "none", "graph_only", "headsup_noedges"]
PROMPT = """You are completing Python code in a repository.
{context}# Current file: {path}
{prompt}
---
The code above ends at the cursor, in the middle of a line. Write only the code that completes the current \
line (no explanation, no code fences, nothing after the end of that line). Return it as `completion`."""


def first_line(s: str) -> str:
    for ln in s.splitlines():
        if ln.strip():
            return ln
    return ""


def codex_cmd() -> list[str]:
    cmd = L4.codex_cmd()
    i = cmd.index("--output-schema")
    cmd[i + 1] = str(SCHEMA_FILE)
    return cmd


def call(prompt: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="l6-") as d:
        out = Path(d) / "answer.json"
        t0 = time.perf_counter()
        try:
            r = subprocess.run(codex_cmd() + ["-C", d, "-o", str(out), "-"], input=prompt, capture_output=True,
                               text=True, encoding="utf-8", timeout=L4.TIMEOUT)
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "seconds": L4.TIMEOUT}
        secs = time.perf_counter() - t0
        usage, items = {}, []
        for line in r.stdout.splitlines():
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "turn.completed":
                usage = ev.get("usage", {})
            if ev.get("type") == "item.completed":
                items.append(ev["item"].get("type"))
        tools = [t for t in items if t not in L4.OK_ITEMS]
        answer = None
        if out.exists():
            try:
                answer = json.loads(out.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                answer = None
        ok = isinstance(answer, dict) and set(answer) == {"completion"} and isinstance(answer["completion"], str)
        status = "error" if r.returncode else ("ok" if ok else "invalid_json")
        return {"status": status, "answer": answer, "usage": usage, "seconds": round(secs, 1),
                "tool_items": tools, "contaminated": bool(tools)}


def contexts(tid: str, tasks: dict) -> dict[str, str]:
    rec = json.loads((OUT / "ctx_test" / (tid.replace("/", "__") + ".json")).read_text(encoding="utf-8"))
    out = {"none": "", "vector": tasks[tid]["vector"] + "\n", "headsup": rec["headsup"] + "\n",
           "graph_only": rec["graph_only"] + "\n"}
    ne = OUT / "ctx_test_noedges" / (tid.replace("/", "__") + ".json")
    if ne.exists():
        out["headsup_noedges"] = json.loads(ne.read_text(encoding="utf-8"))["headsup"] + "\n"
    return out


def run(arms: list[str], workers: int) -> None:
    SCHEMA_FILE.write_text(json.dumps(SCHEMA), encoding="utf-8")
    tasks = load_tasks()
    ids = json.loads((DATA / "test400.json").read_text(encoding="utf-8"))
    done = set()
    if RUNS.exists():
        for line in RUNS.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["task_id"], r["arm"]))
    jobs = []
    for tid in ids:  # arms interleaved per task so a partial run stays paired
        ctx = contexts(tid, tasks)
        for arm in arms:
            if (tid, arm) not in done:
                jobs.append((tid, arm, PROMPT.format(context=ctx[arm], path=tasks[tid]["meta"]["file"],
                                                     prompt=tasks[tid]["prompt"])))
    lock = threading.Lock()
    n = [0]

    def work(job):
        tid, arm, prompt = job
        res = call(prompt)
        if res["status"] in ("error", "timeout"):
            first = res
            res = call(prompt)
            res["first_attempt"] = {k: first.get(k) for k in ("status", "seconds")}
        res.update(task_id=tid, arm=arm, model=L4.MODEL, effort=L4.EFFORT)
        with lock:
            with RUNS.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(res) + "\n")
            n[0] += 1
            comp = (res.get("answer") or {}).get("completion", "")
            print(f"{n[0]}/{len(jobs)} {tid} {arm} {res['status']} {res.get('seconds')} {first_line(comp)[:60]!r}",
                  flush=True)

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(work, jobs))


# ---------- scoring ----------

def edit_sim(a: str, b: str) -> float:
    try:
        from rapidfuzz import fuzz
        return fuzz.ratio(a, b)
    except ImportError:
        import difflib
        return 100 * difflib.SequenceMatcher(None, a, b).ratio()


def strip_comment(line: str) -> str:
    """Drop a trailing # comment (tokenizer-aware, so '#' inside strings stays), as the official scorer does."""
    import io
    import tokenize
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(line).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return line.strip()
    for t in toks:
        if t.type == tokenize.COMMENT:
            return line[:t.start[1]].rstrip()
    return line.strip()


def score(pred: str, gt: str) -> dict:
    p, g = first_line(pred).strip(), gt.strip()
    off = float(strip_comment(p) == strip_comment(g))
    pid = [t for t in IDENT.findall(p) if t not in SKIP]
    gid = [t for t in IDENT.findall(g) if t not in SKIP]
    return {"em": float(p == g), "es": edit_sim(p, g), "id_em": float(pid == gid), "em_nocomment": off}


def boot(a: list[float], b: list[float], n: int = 10000) -> tuple[float, float, float]:
    rng = random.Random(42)
    d = [x - y for x, y in zip(a, b)]
    m = len(d)
    means = sorted(sum(d[rng.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return sum(d) / m, means[int(0.025 * n)], means[int(0.975 * n) - 1]


def report() -> None:
    tasks = load_tasks()
    ids = json.loads((DATA / "test400.json").read_text(encoding="utf-8"))
    rows: dict[tuple[str, str], dict] = {}
    dup = 0
    for line in RUNS.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if (r["task_id"], r["arm"]) in rows:
            dup += 1
            continue
        rows[(r["task_id"], r["arm"])] = r
    arms = [a for a in ARMS if any((t, a) in rows for t in ids)]
    res = {"n_tasks": len(ids), "duplicates_ignored": dup, "arms": {}, "tests": {}}

    def em_rows(a: str, ts: list[str]) -> list[dict]:
        out = []
        for t in ts:
            r = rows[(t, a)]
            pred = (r.get("answer") or {}).get("completion", "") if r["status"] == "ok" else ""
            out.append(score(pred, tasks[t]["groundtruth"]))
        return out

    for a in arms:
        ts = [t for t in ids if (t, a) in rows]
        s = em_rows(a, ts)
        u = [rows[(t, a)].get("usage") or {} for t in ts]
        res["arms"][a] = {
            "n": len(ts), "em": sum(x["em"] for x in s) / len(s), "es": sum(x["es"] for x in s) / len(s),
            "id_em": sum(x["id_em"] for x in s) / len(s),
            "failed": sum(rows[(t, a)]["status"] != "ok" for t in ts),
            "contaminated": sum(bool(rows[(t, a)].get("contaminated")) for t in ts),
            "median_seconds": median(rows[(t, a)].get("seconds") or 0 for t in ts),
            "median_input_tokens": median(x.get("input_tokens", 0) for x in u),
            "median_output_tokens": median(x.get("output_tokens", 0) for x in u),
        }
    for a, b in (("headsup", "vector"), ("graph_only", "vector"), ("vector", "none"), ("headsup", "none"),
                 ("headsup", "graph_only"), ("headsup", "headsup_noedges")):
        if a in arms and b in arms:
            ts = [t for t in ids if (t, a) in rows and (t, b) in rows]
            sa, sb = em_rows(a, ts), em_rows(b, ts)
            ea, eb = [x["em"] for x in sa], [x["em"] for x in sb]
            bb = sum(1 for x, y in zip(ea, eb) if x > y)
            cc = sum(1 for x, y in zip(ea, eb) if x < y)
            d, lo, hi = boot(ea, eb)
            ds, slo, shi = boot([x["es"] for x in sa], [x["es"] for x in sb])
            res["tests"][f"{a} vs {b}"] = {"n": len(ts), "em_a": sum(ea) / len(ea), "em_b": sum(eb) / len(eb),
                                           "em_diff": d, "em_ci": [lo, hi], "wins": bb, "losses": cc,
                                           "mcnemar_p": L4.mcnemar_exact(bb, cc), "es_diff": ds, "es_ci": [slo, shi]}
    # Sensitivity analyses (not the primary test): official-style comment removal, and test tasks whose
    # repository never appears in dev100 (the design set).
    dev_repos = {tasks[t]["meta"]["repository"] for t in json.loads((DATA / "dev100.json").read_text(encoding="utf-8"))}
    disjoint = [t for t in ids if tasks[t]["meta"]["repository"] not in dev_repos]
    sens = {}
    for name, ts, key in (("comments removed (official style)", ids, "em_nocomment"),
                          ("repo-disjoint from dev", disjoint, "em")):
        ts = [t for t in ts if (t, "headsup") in rows and (t, "vector") in rows]
        ea = [x[key] for x in em_rows("headsup", ts)]
        eb = [x[key] for x in em_rows("vector", ts)]
        d, lo, hi = boot(ea, eb)
        sens[name] = {"n": len(ts), "headsup": sum(ea) / len(ea), "vector": sum(eb) / len(eb), "diff": d,
                      "ci": [lo, hi], "wins": sum(x > y for x, y in zip(ea, eb)),
                      "losses": sum(x < y for x, y in zip(ea, eb))}
    res["sensitivity"] = sens
    (ROOT / "eval" / "results").mkdir(exist_ok=True)
    (ROOT / "eval" / "results" / RESULT_NAME).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"tasks {len(ids)} (duplicates ignored {dup})")
    for a, v in res["arms"].items():
        print(f"  {a:11} n={v['n']} EM {v['em']:.3f}  ES {v['es']:.1f}  idEM {v['id_em']:.3f}  failed {v['failed']} "
              f"contaminated {v['contaminated']}  median {v['median_seconds']}s {v['median_input_tokens']} tok")
    for k, v in res["sensitivity"].items():
        print(f"  sensitivity {k}: n={v['n']} headsup {v['headsup']:.3f} vector {v['vector']:.3f} "
              f"diff {v['diff']:+.3f} [{v['ci'][0]:+.3f}, {v['ci'][1]:+.3f}] W/L {v['wins']}/{v['losses']}")
    for k, v in res["tests"].items():
        print(f"  {k:24} n={v['n']} {v['em_a']:.3f} vs {v['em_b']:.3f} EM {v['em_diff']:+.3f} [{v['em_ci'][0]:+.3f}, {v['em_ci'][1]:+.3f}] "
              f"W/L {v['wins']}/{v['losses']} p={v['mcnemar_p']:.4f}  ES {v['es_diff']:+.1f} "
              f"[{v['es_ci'][0]:+.1f}, {v['es_ci'][1]:+.1f}]")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "report"])
    ap.add_argument("--arms", default="vector,headsup")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--model", default=None, help="second-model replication, e.g. gpt-6.3-astra (own run file)")
    ap.add_argument("--effort", default=None)
    a = ap.parse_args()
    if a.model:
        tag = a.model.replace(".", "").replace("-", "_")
        L4.MODEL, L4.EFFORT = a.model, a.effort or L4.EFFORT
        RUNS = OUT / f"runs_test_{tag}.jsonl"
        RESULT_NAME = f"layer6_cceval_{tag}.json"
    if a.cmd == "run":
        run([x for x in a.arms.split(",") if x], a.workers)
    else:
        report()
