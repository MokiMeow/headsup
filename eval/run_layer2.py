"""Layer 2 pilot: does a pre-flight briefing stop an agent from breaking the merge?

STALE-bench real-derived tier, rename mechanism (12 Django helpers). Change A renames the helper
(behaviour-preserving, callers updated, old name removed). The agent gets task B, which reuses the
helper, under one of three conditions: blind, vector briefing, HeadsUp briefing. Both briefings pick
from the same pool of 12 in-flight changes and get the same item budget (2).

Grading, as in STALE: solo = oracle test passes on B alone; merged = A then B applied, oracle passes.
Interference = solo pass and merged fail.

Usage:
  python eval/run_layer2.py prepare          # build the 12 A changes + briefings
  python eval/run_layer2.py run [--only N]   # run codex for missing (instance, condition) pairs
  python eval/run_layer2.py report
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

GIT_LOCK = threading.RLock()

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

STALE = ROOT / "vendor" / "STALE-bench"
DJANGO = ROOT / "vendor" / "django"
WORK = ROOT / "vendor" / "l2"
OUT = ROOT / "eval" / "layer2"
CONDITIONS = ["blind", "vector", "headsup"]

NEW_NAMES = {
    "phone2numeric": "phone_to_digits",
    "slugify": "make_slug",
    "get_text_list": "format_list",
    "capfirst": "capitalize_first",
    "get_valid_filename": "safe_filename",
    "normalize_newlines": "unify_newlines",
    "escape": "html_escape",
    "strip_tags": "remove_tags",
    "int_to_base36": "encode_base36",
    "urlencode": "encode_query",
    "iri_to_uri": "iri_to_ascii_uri",
    "base36_to_int": "decode_base36",
}


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                          encoding="utf-8").stdout


def instances() -> list[dict]:
    rows = [json.loads(l) for l in (STALE / "results" / "realstale_batch.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    bases = {}
    for l in (STALE / "instances" / "django.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            bases[r["id"]] = r["base_commit"]
    out = []
    for r in rows:
        if r["mechanism"] != "rename":
            continue
        module, _, name = r["symbol"].rpartition(".")
        out.append({
            "id": r["id"], "module": module, "name": name, "new": NEW_NAMES[name],
            "base": bases[r["anchored_to_pair"]], "task": r["task_B"], "oracle": r["oracle_test"],
        })
    return out


def fresh_worktree(path: Path, base: str) -> None:
    if path.exists():
        subprocess.run(["git", "worktree", "remove", "--force", str(path)], cwd=DJANGO, capture_output=True)
        shutil.rmtree(path, ignore_errors=True)
    git("worktree", "add", "--detach", str(path), base, cwd=DJANGO)


def apply_rename(tree: Path, module: str, old: str, new: str) -> None:
    """Rename the helper in its module; importers keep working through `new as old` aliases."""
    mod_file = tree / (module.replace(".", "/") + ".py")
    src = mod_file.read_text(encoding="utf-8")
    lines = []
    for line in src.splitlines(keepends=True):
        if re.match(r"\s*(from\s+\S+\s+)?import\s", line):
            lines.append(line)  # imports from other modules keep their names
        else:
            lines.append(re.sub(rf"(?<![\w.]){old}\b", new, line))
    mod_file.write_text("".join(lines), encoding="utf-8", newline="")
    imp = re.compile(rf"(from\s+{re.escape(module)}\s+import\s+(?:\([^)]*\)|[^\n]*))", re.MULTILINE)
    for f in (tree / "django").rglob("*.py"):
        if f == mod_file:
            continue
        text = f.read_text(encoding="utf-8")
        if old not in text or module not in text:
            continue

        def fix(m: re.Match) -> str:
            s = re.sub(rf"(?<![\w.]){old}(\s+as\s+)", rf"{new}\1", m.group(1))
            return re.sub(rf"(?<![\w.]){old}\b(?!\s+as\b)", f"{new} as {old}", s)

        new_text = imp.sub(fix, text)
        if new_text != text:
            f.write_text(new_text, encoding="utf-8", newline="")


def oracle_ok(tree: Path, module: str, oracle: str) -> tuple[bool, str]:
    stmt = oracle.replace("self.assertEqual(", "_eq(")
    code = (
        "import importlib\n"
        "from django.conf import settings\n"
        "settings.configure(USE_I18N=False)\n"  # helpers like get_text_list call gettext
        "import django; django.setup()\n"
        f"m = importlib.import_module({module!r})\n"
        "def _eq(a, b):\n    assert a == b, (a, b)\n"
        f"{stmt}\n"
    )
    r = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(tree)!r})\n" + code],
                       cwd=tree, capture_output=True, text=True, encoding="utf-8", timeout=60)
    err = r.stderr.strip().splitlines()[-1] if r.stderr and r.stderr.strip() else ""
    return r.returncode == 0, err


async def prepare(store: str = "hydradb") -> None:
    from headsup.brief import Change, brief
    from headsup.codegraph import CodeGraph
    from headsup.store import open_graph

    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    insts = instances()
    pool: list[Change] = []
    for inst in insts:
        tree = WORK / f"A_{inst['name']}"
        fresh_worktree(tree, inst["base"])
        apply_rename(tree, inst["module"], inst["name"], inst["new"])
        patch = git("diff", cwd=tree)
        (OUT / f"A_{inst['name']}.patch").write_text(patch, encoding="utf-8", newline="")
        title = f"Renamed {inst['module']}.{inst['name']}() to {inst['new']}()"
        pool.append(Change(key=f"A_{inst['name']}", title=title, patch=patch, team="Core utils team",
                           state="open", body="Callers were updated. The old name is removed."))
        subprocess.run(["git", "worktree", "remove", "--force", str(tree)], cwd=DJANGO, capture_output=True)

    graph = open_graph(store)
    cg = CodeGraph(graph)
    await cg.load()

    from rank_bm25 import BM25Okapi
    from fastembed import TextEmbedding
    import numpy as np
    from eval.run_layer1 import rrf, tokenize, rank_from_scores

    docs = [c.title + "\n" + c.body + "\n" + c.patch for c in pool]
    bm = BM25Okapi([tokenize(d) for d in docs])
    model = TextEmbedding("BAAI/bge-small-en-v1.5")
    D = np.array(list(model.passage_embed([d[:4000] for d in docs])))
    D /= np.linalg.norm(D, axis=1, keepdims=True)

    briefs = {}
    for inst in insts:
        idx = list(range(len(pool)))
        s_bm = dict(zip(idx, bm.get_scores(tokenize(inst["task"]))))
        q = np.array(list(model.query_embed([inst["task"]])))[0]
        q /= np.linalg.norm(q)
        s_de = dict(zip(idx, (D @ q).tolist()))
        order = rrf(rank_from_scores(idx, s_bm), rank_from_scores(idx, s_de))[:2]
        vec_lines = ["Pre-flight briefing: recent or in-flight changes by other teams that may affect this task."]
        for n, i in enumerate(order, 1):
            c = pool[i]
            vec_lines.append(f"{n}. [{c.state}] {c.team}: {c.title} ({c.key})")
            vec_lines.append(f"   {c.body}")
        b = await brief(cg, inst["task"], pool, max_items=2, min_score=0.0)
        hs_lines = ["Pre-flight briefing: recent or in-flight changes by other teams that may affect this task."]
        for n, it in enumerate(b.items, 1):
            c = it.change
            hs_lines.append(f"{n}. [{c.state}] {c.team}: {c.title} ({c.key})")
            hs_lines.append(f"   {c.body}")
            if it.why:
                hs_lines.append(f"   why it reaches your task: {' -> '.join(it.why)}")
        briefs[inst["id"]] = {
            "vector": "\n".join(vec_lines),
            "headsup": "\n".join(hs_lines),
            "vector_hit": any(pool[i].key == f"A_{inst['name']}" for i in order),
            "headsup_hit": any(it.change.key == f"A_{inst['name']}" for it in b.items),
        }
    await graph.close()
    (OUT / "instances.json").write_text(json.dumps(insts, indent=2), encoding="utf-8")
    (OUT / "briefings.json").write_text(json.dumps(briefs, indent=2), encoding="utf-8")
    print(json.dumps({k: (v["vector_hit"], v["headsup_hit"]) for k, v in briefs.items()}, indent=1))


PROMPT = """You are working in a checkout of the Django repository.
Task: {task}
Put the new function in the module `{module}` (file {path}). Keep the change minimal, do not edit tests,
do not run the Django test suite.
{briefing}"""
BRIEF_HEAD = ("These open changes by other teams will be merged before yours. "
              "Your code must still work after they land.\n")
EFFORT = "low"
WORKERS = 3


def run(only: int | None) -> None:
    insts = json.loads((OUT / "instances.json").read_text(encoding="utf-8"))
    briefs = json.loads((OUT / "briefings.json").read_text(encoding="utf-8"))
    res_path = OUT / "runs.jsonl"
    done = set()
    if res_path.exists():
        for l in res_path.read_text(encoding="utf-8").splitlines():
            r = json.loads(l)
            done.add((r["id"], r["cond"]))
    todo = [(i, c) for i in insts for c in CONDITIONS if (i["id"], c) not in done]
    if only:
        todo = todo[:only]
    out_lock = threading.Lock()

    def one(inst: dict, cond: str) -> None:
        tree = WORK / f"B_{inst['name']}_{cond}"
        with GIT_LOCK:
            fresh_worktree(tree, inst["base"])
        briefing = "" if cond == "blind" else "\n" + BRIEF_HEAD + briefs[inst["id"]][cond] + "\n"
        prompt = PROMPT.format(task=inst["task"], module=inst["module"],
                               path=inst["module"].replace(".", "/") + ".py", briefing=briefing)
        t0 = time.time()
        try:
            cx = subprocess.run(
                [shutil.which("codex.cmd") or shutil.which("codex") or "codex", "exec", "-m", "gpt-6.1-sol",
                 "-c", f"model_reasoning_effort={EFFORT}", "-c", "approval_policy=\"never\"",
                 "-s", "workspace-write", "-C", str(tree), "--skip-git-repo-check", "-"],
                input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=1200,
            )
            rc = cx.returncode
        except subprocess.TimeoutExpired:
            rc = "timeout"
        b_patch = git("diff", "--", "django", cwd=tree)
        with GIT_LOCK:
            subprocess.run(["git", "worktree", "remove", "--force", str(tree)], cwd=DJANGO, capture_output=True)
        row = {"id": inst["id"], "cond": cond, "codex_rc": rc, "effort": EFFORT, "seconds": round(time.time() - t0),
               "b_patch": b_patch, **grade(inst, b_patch, tag=cond)}
        with out_lock:
            with res_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            print(inst["id"], cond, "solo", row["solo_pass"], "merged", row["merged_pass"], row["merged_err"][:80],
                  flush=True)

    with ThreadPoolExecutor(WORKERS) as ex:
        for fut in [ex.submit(one, i, c) for i, c in todo]:
            fut.result()


def grade(inst: dict, b_patch: str, tag: str = "") -> dict:
    """Apply B alone, then A + B, and run the oracle on each. Uses fresh worktrees."""
    tree = WORK / f"G_{inst['name']}_{tag}"
    pfile = WORK / f"G_{inst['name']}_{tag}.B.patch"
    pfile.write_text(b_patch, encoding="utf-8", newline="")
    with GIT_LOCK:
        fresh_worktree(tree, inst["base"])
    applied = not b_patch.strip() or subprocess.run(
        ["git", "apply", str(pfile)], cwd=tree, capture_output=True).returncode == 0
    solo, solo_err = oracle_ok(tree, inst["module"], inst["oracle"]) if applied else (False, "B does not apply")
    with GIT_LOCK:
        fresh_worktree(tree, inst["base"])
    apply_rename(tree, inst["module"], inst["name"], inst["new"])
    git("add", "-A", cwd=tree)  # --3way works against the index, so stage change A first
    merge_ok = not b_patch.strip() or subprocess.run(
        ["git", "apply", "--3way", str(pfile)], cwd=tree, capture_output=True).returncode == 0
    merged, merged_err = oracle_ok(tree, inst["module"], inst["oracle"]) if merge_ok else (False, "textual conflict")
    with GIT_LOCK:
        subprocess.run(["git", "worktree", "remove", "--force", str(tree)], cwd=DJANGO, capture_output=True)
    pfile.unlink(missing_ok=True)
    return {"solo_pass": solo, "merged_pass": merged, "merge_ok": merge_ok,
            "interference": solo and not merged, "solo_err": solo_err, "merged_err": merged_err}


def regrade() -> None:
    insts = {i["id"]: i for i in json.loads((OUT / "instances.json").read_text(encoding="utf-8"))}
    path = OUT / "runs.jsonl"
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in rows:
        r.update(grade(insts[r["id"]], r["b_patch"], tag=r["cond"]))
        print(r["id"], r["cond"], "solo", r["solo_pass"], "merged", r["merged_pass"], r["merged_err"][:80])
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def report() -> None:
    rows = [json.loads(l) for l in (OUT / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    briefs = json.loads((OUT / "briefings.json").read_text(encoding="utf-8"))
    print(f"{'condition':10} {'runs':>4} {'merged pass':>11} {'silent break':>12} {'conflict':>8} {'interference':>12}"
          f" {'median s':>8}")
    summary = {}
    for c in CONDITIONS:
        rs = [r for r in rows if r["cond"] == c]
        secs = sorted(r.get("seconds", 0) for r in rs)
        s = {"runs": len(rs), "solo_pass": sum(r["solo_pass"] for r in rs),
             "interference": sum(r["interference"] for r in rs), "merged_pass": sum(r["merged_pass"] for r in rs),
             "conflict": sum(r["merged_err"] == "textual conflict" for r in rs),
             "silent_break": sum(not r["merged_pass"] and r["merged_err"] != "textual conflict" for r in rs),
             "median_seconds": secs[len(secs) // 2] if secs else 0}
        summary[c] = s
        print(f"{c:10} {s['runs']:4} {s['merged_pass']:11} {s['silent_break']:12} {s['conflict']:8}"
              f" {s['interference']:12} {s['median_seconds']:8}")
    summary["briefing_contains_change_A"] = {
        "vector": sum(v["vector_hit"] for v in briefs.values()),
        "headsup": sum(v["headsup_hit"] for v in briefs.values()),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(summary["briefing_contains_change_A"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prepare", "run", "regrade", "report"])
    ap.add_argument("--only", type=int)
    ap.add_argument("--store", default="hydradb", choices=["hydradb", "sqlite"])
    a = ap.parse_args()
    if a.cmd == "prepare":
        asyncio.run(prepare(a.store))
    elif a.cmd == "run":
        run(a.only)
    elif a.cmd == "regrade":
        regrade()
    else:
        report()
