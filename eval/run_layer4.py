"""Layer 4, step 2: the same LLM reads each arm's context and localizes the fix. Protocol: PREREG_LAYER4.md

  python eval/run_layer4.py run    --split lite --store sqlite [--arms vector,headsup,no_edges,issue_only] [--limit N]
  python eval/run_layer4.py report --split lite --store sqlite

LLM: gpt-6.1-sol through `codex exec`, reasoning effort low, in an empty directory, read-only sandbox, user
config and rules ignored, and every tool feature disabled (shell, exec, apps, browser, code mode). The event
stream is audited: any tool item marks the run contaminated. The model sees only the prompt below.
"""
from __future__ import annotations

import argparse
import json
import math
from statistics import median
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from run_layer1 import paired_bootstrap  # noqa: E402

L4 = ROOT / "eval" / "layer4"
MODEL, EFFORT, WORKERS, TIMEOUT = "gpt-6.1-sol", "low", 4, 600
ARMS = ["vector", "headsup", "no_edges", "issue_only"]
RUN_SUFFIX = ""  # "" for the primary model; "_astra" for the declared replication
DISABLE = ["shell_tool", "unified_exec", "apps", "browser_use", "browser_use_external", "in_app_browser",
           "tool_suggest", "code_mode_host", "sleep_tool"]
OK_ITEMS = {"agent_message", "reasoning", "error"}
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["files", "functions"],
    "properties": {
        "files": {"type": "array", "maxItems": 3, "items": {"type": "string"}},
        "functions": {"type": "array", "maxItems": 5, "items": {
            "type": "object", "additionalProperties": False, "required": ["path", "name"],
            "properties": {"path": {"type": "string"}, "name": {"type": "string"}}}},
    },
}
PROMPT = """You are localizing a bug fix in the Django repository. Below is a GitHub issue and context retrieved \
from the repository at the commit where the issue was filed. You cannot see anything else and you have no tools.

Decide which file and which functions must be edited to fix the issue.
- files: up to 3 repository-relative paths (like django/db/models/query.py), most likely first.
- functions: up to 5 places to edit, most likely first, each with its path and its qualified name inside the \
file: `function`, `Class.method`, or `<module>` for module-level code such as a constant.
Answer with JSON only.

=== ISSUE ===
{issue}

=== CONTEXT ===
{context}
"""


def codex_cmd() -> list[str]:
    exe = shutil.which("codex.cmd") or shutil.which("codex") or "codex"
    cmd = [exe, "exec", "-m", MODEL, "-c", f"model_reasoning_effort={EFFORT}", "-s", "read-only",
           "--skip-git-repo-check", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--json",
           "--output-schema", str(L4 / "schema.json")]
    for f in DISABLE:
        cmd += ["--disable", f]
    return cmd


def call(prompt: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="l4-") as d:
        out = Path(d) / "answer.json"
        t0 = time.perf_counter()
        try:
            r = subprocess.run(codex_cmd() + ["-C", d, "-o", str(out), "-"], input=prompt, capture_output=True,
                               text=True, encoding="utf-8", timeout=TIMEOUT)
            rc = r.returncode
            stream = r.stdout
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "seconds": TIMEOUT}
        secs = time.perf_counter() - t0
        usage, items = {}, []
        for line in stream.splitlines():
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "turn.completed":
                usage = ev.get("usage", {})
            if ev.get("type") == "item.completed":
                items.append(ev["item"].get("type"))
        tools = [t for t in items if t not in OK_ITEMS]
        answer = None
        if out.exists():
            try:
                answer = json.loads(out.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                answer = None
        if rc:
            status = "error"  # a nonzero exit never counts, even if a file was written
        elif answer is None or not valid(answer):
            status = "invalid_json"
        else:
            status = "ok"
        return {"status": status, "answer": answer, "usage": usage, "seconds": round(secs, 1),
                "tool_items": tools, "contaminated": bool(tools), "rc": rc}


def valid(a) -> bool:
    """Independent check of the output schema (the CLI is asked to enforce it, but we do not trust that)."""
    if not isinstance(a, dict) or set(a) != {"files", "functions"}:
        return False
    if not isinstance(a["files"], list) or len(a["files"]) > 3 or not all(isinstance(x, str) for x in a["files"]):
        return False
    fs = a["functions"]
    return isinstance(fs, list) and len(fs) <= 5 and all(
        isinstance(f, dict) and set(f) == {"path", "name"} and all(isinstance(f[k], str) for k in f) for f in fs)


def ctx_key(arm: str, share: float) -> str:
    return arm if arm == "vector" else f"{arm}@{share}"


def run(split: str, store: str, arms: list[str], limit: int | None, share: float) -> None:
    tag = f"{split}_{store}" + RUN_SUFFIX
    (L4 / "schema.json").write_text(json.dumps(SCHEMA), encoding="utf-8")
    in_dir = L4 / f"inputs_{split}_{store}"  # same frozen contexts for every model
    files = sorted(in_dir.glob("*.json"))
    if limit:
        files = files[:limit]
    res = L4 / f"runs_{tag}.jsonl"
    done = set()
    if res.exists():
        for l in res.read_text(encoding="utf-8").splitlines():
            r = json.loads(l)
            done.add((r["instance_id"], r["arm"]))
    jobs = []
    for k, f in enumerate(files):
        inp = json.loads(f.read_text(encoding="utf-8"))
        rot = arms[k % len(arms):] + arms[:k % len(arms)]  # interleave arm order
        for arm in rot:
            if (inp["instance_id"], arm) not in done:
                ctx = "(no retrieved context)" if arm == "issue_only" else inp["contexts"][ctx_key(arm, share)]
                prompt = PROMPT
                if split == "sgloc":  # Layer 5: same prompt, repository named per eval/PREREG_SGLOC.md
                    prompt = PROMPT.replace("the Django repository", "the SelfGraph repository (a Python library)") \
                                   .replace("django/db/models/query.py", "src/selfgraph/client.py")
                jobs.append((inp["instance_id"], arm, prompt.format(issue=inp["issue"], context=ctx)))
    lock = threading.Lock()
    print(f"{len(jobs)} calls to make", flush=True)

    def one(job):
        iid, arm, prompt = job
        r = call(prompt)
        if r["status"] == "error":
            time.sleep(20)
            first = r
            r = call(prompt)  # frozen policy: one retry on a process error, then it counts as a miss
            r["first_attempt"] = first  # kept, so time and tokens of both attempts are reported
            r["seconds_total"] = round(first.get("seconds", 0) + r.get("seconds", 0), 1)
        r.update({"instance_id": iid, "arm": arm, "model": MODEL, "effort": EFFORT})
        with lock:
            with res.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(r) + "\n")
            print(iid, arm, r["status"], r.get("seconds"), (r.get("answer") or {}).get("files", [])[:1],
                  "CONTAMINATED" if r.get("contaminated") else "", flush=True)

    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(one, jobs))


def norm_path(p: str) -> str:
    """Strict: only slashes, surrounding space and a leading ./ or / are normalized."""
    p = p.strip().replace("\\", "/")
    while p.startswith(("./", "/")):
        p = p[2:] if p.startswith("./") else p[1:]
    return p


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def report(split: str, store: str) -> None:
    tag = f"{split}_{store}"
    rtag = tag + RUN_SUFFIX
    gold = {json.loads(f.read_text())["instance_id"]: json.loads(f.read_text())
            for f in (L4 / f"gold_{tag}").glob("*.json")}
    runs, dupes = {}, 0
    for l in (L4 / f"runs_{rtag}.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(l)
        if (r["instance_id"], r["arm"]) in runs:
            dupes += 1  # first record wins; duplicates are counted, never silently replace a result
            continue
        runs[(r["instance_id"], r["arm"])] = r
    arms = [a for a in ARMS if any(k[1] == a for k in runs)]
    ids = sorted(gold)  # every instance counts; a missing run is scored as a miss and reported
    missing = {a: sum((i, a) not in runs for i in ids) for a in arms}
    for i in ids:
        for a in arms:
            runs.setdefault((i, a), {"status": "missing", "answer": None, "usage": {}, "seconds": 0})
    eligible = [i for i in ids if any(s["kind"] == "function" for ss in gold[i]["gold_scopes"].values() for s in ss)]

    def scores(arm: str) -> dict[str, list[float]]:
        out = {"file@1": [], "file@3": [], "fn_recall@5": [], "fn_all@5": [], "fn_any@5": []}
        for i in ids:
            r, gd = runs[(i, arm)], gold[i]
            ans = r.get("answer") or {}
            pf = [norm_path(p) for p in ans.get("files", [])]
            out["file@1"].append(1.0 if pf[:1] and pf[0] in gd["gold_files"] else 0.0)
            out["file@3"].append(1.0 if any(p in gd["gold_files"] for p in pf[:3]) else 0.0)
            if i in eligible:
                want = {(p, s["qual"]) for p, ss in gd["gold_scopes"].items() for s in ss if s["kind"] == "function"}
                got = {(norm_path(f.get("path", "")), f.get("name", "").strip()) for f in ans.get("functions", [])[:5]}
                hit = len(want & got)
                out["fn_recall@5"].append(hit / len(want))
                out["fn_all@5"].append(1.0 if hit == len(want) else 0.0)
                out["fn_any@5"].append(1.0 if hit else 0.0)
        return out

    S = {a: scores(a) for a in arms}
    summary = {"split": split, "store": store, "n": len(ids), "eligible": len(eligible), "model": MODEL,
               "effort": EFFORT, "arms": {}, "comparisons": {}}
    print(f"n={len(ids)}  function-eligible={len(eligible)}")
    print(f"{'arm':11} {'file@1':>7} {'file@3':>7} {'fnRec@5':>8} {'fnAll@5':>8} {'fnAny@5':>8} {'in tok':>8} "
          f"{'out tok':>8} {'median s':>8} {'bad':>4} {'tools':>5}")
    for a in arms:
        rs = [runs[(i, a)] for i in ids]
        u = lambda r, k: (r.get("usage") or {}).get(k, 0) + ((r.get("first_attempt") or {}).get("usage") or {}).get(k, 0)
        m = {k: (sum(v) / len(v) if v else 0.0) for k, v in S[a].items()}
        m.update({
            "median_input_tokens": median([u(r, "input_tokens") for r in rs]),
            "median_cached_input_tokens": median([u(r, "cached_input_tokens") for r in rs]),
            "median_output_tokens": median([u(r, "output_tokens") for r in rs]),
            "median_reasoning_tokens": median([u(r, "reasoning_output_tokens") for r in rs]),
            "median_seconds": median([r.get("seconds_total", r.get("seconds", 0)) for r in rs]),
            "failures": sum(r["status"] != "ok" for r in rs), "missing": missing[a],
            "contaminated": sum(bool(r.get("contaminated")) for r in rs)})
        summary["arms"][a] = m
        summary["duplicates_ignored"] = dupes
        print(f"{a:11} {m['file@1']:7.3f} {m['file@3']:7.3f} {m['fn_recall@5']:8.3f} {m['fn_all@5']:8.3f} "
              f"{m['fn_any@5']:8.3f} {m['median_input_tokens']:8} {m['median_output_tokens']:8} "
              f"{m['median_seconds']:8} {m['failures']:4} {m['contaminated']:5}")
    for x, y in (("headsup", "vector"), ("headsup", "no_edges"), ("no_edges", "vector"), ("vector", "issue_only")):
        if x in S and y in S:
            for metric in ("fn_recall@5", "file@1", "fn_all@5"):
                a_, b_ = S[x][metric], S[y][metric]
                bs = paired_bootstrap(a_, b_)
                wins = sum(p > q for p, q in zip(a_, b_))
                losses = sum(p < q for p, q in zip(a_, b_))
                bs["mcnemar_p"] = mcnemar_exact(wins, losses) if metric != "fn_recall@5" else None
                summary["comparisons"][f"{x}_vs_{y}:{metric}"] = bs
                print(f"{x} vs {y} {metric}: {bs['mean_diff']:+.3f} (CI {bs['ci95_low']:+.3f} to {bs['ci95_high']:+.3f}) "
                      f"W/T/L {bs['wins']}/{bs['ties']}/{bs['losses']}"
                      + (f" McNemar p={bs['mcnemar_p']:.3f}" if bs["mcnemar_p"] is not None else ""))
    (ROOT / "eval" / "results").mkdir(exist_ok=True)
    (ROOT / "eval" / "results" / f"layer4_{rtag}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "report"])
    ap.add_argument("--split", default="dev", choices=["dev", "lite", "sgloc"])
    ap.add_argument("--store", default="sqlite", choices=["sqlite", "hydradb"])
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--limit", type=int)
    frozen = L4 / "share.json"
    ap.add_argument("--share", type=float, default=json.loads(frozen.read_text())["chosen"] if frozen.exists() else 0.5,
                    help="graph share frozen in eval/layer4/share.json")
    ap.add_argument("--replication", action="store_true", help="declared second model: gpt-6.3-astra, effort high")
    a = ap.parse_args()
    if a.replication:
        MODEL, EFFORT, RUN_SUFFIX = "gpt-6.3-astra", "high", "_astra"
    if a.cmd == "run":
        run(a.split, a.store, a.arms.split(","), a.limit, a.share)
    else:
        report(a.split, a.store)
