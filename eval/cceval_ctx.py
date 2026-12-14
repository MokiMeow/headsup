"""Layer 6 (eval/PREREG_CCEVAL.md): build the HeadsUp cross-file context for CrossCodeEval Python tasks.

  python eval/cceval_ctx.py --part dev     # design set (retrieval proxy only)
  python eval/cceval_ctx.py --part test    # frozen test set

For each task the repository is checked out at the task's commit, the current file is removed, and SelfGraph
indexes the rest (`code.index`). The graph then answers: which declarations does the code before the cursor
import, what class is the receiver at the cursor, what does that class extend. Those declarations are rendered
(signatures, attributes, short bodies) in the official CrossCodeEval context format, limited to the same o200k
token count as the task's official vector context. The vector context is used exactly as released.
"""
from __future__ import annotations

import argparse
import asyncio
import builtins
import json
import keyword
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SELFGRAPH_USAGE_REPORT", "off")

import tiktoken  # noqa: E402

from headsup.codegraph import CodeGraph, split_id  # noqa: E402
from headsup.store import open_graph  # noqa: E402

DATA = ROOT / "data" / "cceval"
REPOS = ROOT / "vendor" / "cceval-repos"
OUT = ROOT / "eval" / "layer6"
ENC = tiktoken.get_encoding("o200k_base")
HEAD = "# Here are some relevant code fragments from other files of the repo:\n\n"
SKIP = set(keyword.kwlist) | set(dir(builtins)) | {"self", "cls"}
IDENT = re.compile(r"[A-Za-z_]\w*")


def ntok(s: str) -> int:
    return len(ENC.encode(s, disallowed_special=()))


def load_tasks() -> dict[str, dict]:
    rows = {}
    for name, key in (("line_completion.jsonl", "none"), ("line_completion_rg1_openai_cosine_sim.jsonl", "vector")):
        for line in (DATA / "python" / name).open(encoding="utf-8"):
            r = json.loads(line)
            t = rows.setdefault(r["metadata"]["task_id"], {"meta": r["metadata"], "prompt": r["prompt"],
                                                             "groundtruth": r["groundtruth"]})
            if key == "vector":
                t["vector"] = r["crossfile_context"]["text"]
                t["vector_list"] = r["crossfile_context"]["list"]
    return rows


# ---------- reading the code before the cursor ----------

def imports(prompt: str, cur: str) -> list[tuple[str, str, str | None]]:
    """(alias, module path, imported name or None for a module import)."""
    text = re.sub(r"\(([^)]*)\)", lambda m: m.group(1).replace("\n", " "), prompt)
    pkg = cur.rsplit("/", 1)[0] if "/" in cur else ""
    out = []
    for line in text.splitlines():
        m = re.match(r"\s*from\s+(\.*)([\w.]*)\s+import\s+(.+)", line)
        if m:
            dots, mod, names = len(m.group(1)), m.group(2), m.group(3)
            if dots:
                base = pkg.split("/") if pkg else []
                base = base[:len(base) - (dots - 1)] if dots > 1 else base
                path = "/".join(base + ([mod.replace(".", "/")] if mod else []))
            else:
                path = mod.replace(".", "/")
            for part in names.split(","):
                part = part.strip().rstrip("\\").strip()
                if not part or part == "*":
                    continue
                nm, _, al = part.partition(" as ")
                out.append(((al or nm).strip(), path, nm.strip()))
            continue
        m = re.match(r"\s*import\s+(.+)", line)
        if m:
            for part in m.group(1).split(","):
                nm, _, al = part.strip().partition(" as ")
                nm = nm.strip()
                if nm:
                    out.append(((al.strip() or nm.split(".")[0]), nm.replace(".", "/"), None))
    return out


def var_types(prompt: str) -> dict[str, str]:
    """Variable name -> class name, from `x = Cls(...)`, `x: Cls` and `self.x = Cls(...)` in the prompt."""
    vt = {}
    for m in re.finditer(r"(?:self\.)?(\w+)\s*(?::\s*(?:\"|')?([A-Z]\w*)|=\s*([A-Z]\w*)(?:\.\w+)?\()", prompt):
        vt[m.group(1)] = m.group(2) or m.group(3)
    return vt


def enclosing_bases(prompt: str) -> list[str]:
    lines = prompt.splitlines()
    for line in reversed(lines):
        m = re.match(r"(\s*)class\s+\w+\s*\(([^)]*)\)", line)
        if m:
            return [b.strip().split("[")[0] for b in m.group(2).split(",") if b.strip() and "=" not in b]
        if re.match(r"class\s", line):
            return []
    return []


def receiver(prompt: str) -> list[str]:
    last = prompt.splitlines()[-1] if prompt.splitlines() else ""
    m = re.search(r"((?:[A-Za-z_]\w*(?:\(\))?\.)+)\s*\w*$", last)
    return [p.replace("()", "") for p in m.group(1).split(".") if p] if m else []


# ---------- graph lookups ----------

class Resolver:
    def __init__(self, cg: CodeGraph):
        self.cg = cg
        self.files = sorted(cg.files)

    def file_for(self, path: str) -> str | None:
        for cand in (path + ".py", path + "/__init__.py"):
            if cand in self.cg.files:
                return cand
        hits = [f for f in self.files if f.endswith("/" + path + ".py") or f.endswith("/" + path + "/__init__.py")]
        return min(hits, key=len) if hits else None

    def top_decl(self, file: str, name: str) -> str | None:
        name = name.lower()
        for e in sorted(self.cg.by_file.get(file, ())):
            if split_id(e)[2] == name:
                return e
        return None

    def by_name(self, name: str) -> list[str]:
        return sorted(e for e in self.cg.by_name.get(name.lower(), ()) if "." not in split_id(e)[2])

    def members(self, cls: str) -> list[str]:
        _, path, qual = split_id(cls)
        return sorted((e for e in self.cg.by_file.get(path, ()) if split_id(e)[2].startswith(qual + ".")
                       and split_id(e)[2].count(".") == qual.count(".") + 1), key=lambda e: self.cg.span.get(e, (0,))[0])

    async def bases(self, cls: str) -> list[str]:
        try:
            res = await self.cg.g.neighbors(cls, depth=1, direction="out", types=["EXTENDS"], limit=10)
        except Exception:
            return []
        return sorted({r.to_entity for r in res.relations if r.type == "EXTENDS" and r.from_entity == cls
                       and r.to_entity in self.cg.span})


# ---------- rendering ----------

def src_lines(repo: Path, path: str, cache: dict) -> list[str]:
    if path not in cache:
        try:
            cache[path] = (repo / path).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            cache[path] = []
    return cache[path]


def header(lines: list[str], a: int) -> list[str]:
    out = []
    for ln in lines[a - 1:a + 5]:
        out.append(ln)
        if ln.rstrip().endswith(":"):
            break
    return out


def render_class(rs: Resolver, cls: str, repo: Path, cache: dict) -> list[str]:
    _, path, _ = split_id(cls)
    lines = src_lines(repo, path, cache)
    a, b, _ = rs.cg.span[cls]
    out = header(lines, a)
    mem = rs.members(cls)
    first = min((rs.cg.span[m][0] for m in mem if m in rs.cg.span), default=b + 1)
    for ln in lines[a + len(out) - 1:first - 1]:  # class-level attributes, enum members, docstring
        if re.match(r"\s+\w+\s*[:=]", ln):
            out.append(ln)
    for m in mem:
        if m not in rs.cg.span:
            continue
        ma, mb, _ = rs.cg.span[m]
        out += header(lines, ma)
        if split_id(m)[2].endswith(".__init__"):
            out += [ln for ln in lines[ma:mb] if re.match(r"\s+self\.\w+\s*[:=]", ln)][:20]
    return out


def render_module(rs: Resolver, path: str, repo: Path, cache: dict) -> list[str]:
    """Outline of a module: re-exports (packages), constants, top-level function and class headers."""
    lines = src_lines(repo, path, cache)
    out = []
    if path.endswith("__init__.py"):
        out += [ln for ln in lines if re.match(r"(from|import)\s", ln)][:30]
    out += [ln for ln in lines if re.match(r"[A-Za-z_]\w*\s*(:[^=]+)?=", ln)][:15]
    tops = sorted((e for e in rs.cg.by_file.get(path, ()) if "." not in split_id(e)[2] and e in rs.cg.span),
                  key=lambda e: rs.cg.span[e][0])
    for e in tops:
        out += header(lines, rs.cg.span[e][0])
    for e in tops:
        if e.startswith("class:"):
            for m in rs.members(e):
                if m in rs.cg.span:
                    out += header(lines, rs.cg.span[m][0])
    return out


def render_func(rs: Resolver, fn: str, repo: Path, cache: dict, body: int = 10) -> list[str]:
    _, path, _ = split_id(fn)
    lines = src_lines(repo, path, cache)
    a, b, _ = rs.cg.span[fn]
    return lines[a - 1:min(b, a - 1 + body)]


def pack(frags: list[tuple[str, list[str]]], budget: int) -> str:
    if ntok(HEAD) > budget:  # never hit in the scored runs (smallest budget is 194 tokens)
        return ""
    text = HEAD
    for path, lines in frags:
        block = f"# the below code fragment can be found in:\n# {path}\n"
        if ntok(text + block) >= budget:
            break
        added = 0
        for ln in lines:
            nxt = block + "# " + ln + "\n"
            if ntok(text + nxt + "\n") > budget:
                break
            block, added = nxt, added + 1
        if added:
            text += block + "\n"
    return text


async def graph_context(cg: CodeGraph, repo: Path, task: dict, budget: int, edges: bool = True) -> tuple[str, dict]:
    rs = Resolver(cg)
    prompt, cur = task["prompt"], task["meta"]["file"]
    alias: dict[str, str] = {}  # name in the current file -> entity id or "file:<path>"
    for al, mod, nm in imports(prompt, cur):
        f = rs.file_for(mod)
        if nm is None:
            if f:
                alias[al] = "file:" + f
            continue
        e = rs.top_decl(f, nm) if f else None
        sub = rs.file_for(mod + "/" + nm)
        if e:
            alias[al] = e
        elif sub:
            alias[al] = "file:" + sub
    types = var_types(prompt)

    def resolve_name(n: str) -> str | None:
        if n in alias:
            return alias[n]
        if n in types and types[n] in alias:
            return alias[types[n]]
        return None

    score: dict[str, float] = {}

    def bump(e: str | None, s: float) -> None:
        if e and (e.startswith("file:") or e in cg.span):
            score[e] = score.get(e, 0.0) + s

    # 1. the receiver chain at the cursor
    chain = receiver(prompt)
    target = None
    if chain:
        head = chain[0]
        if head in ("self", "cls") and len(chain) > 1 and chain[1] in types:
            target = resolve_name(chain[1])
            for part in chain[2:]:
                if target and target in cg.span and not target.startswith("file:"):
                    mem = [m for m in rs.members(target) if split_id(m)[2].rsplit(".", 1)[-1] == part.lower()]
                    target = mem[0] if mem else target
            bump(target, 1000)
        elif head in ("self", "cls", "super"):
            for b in enclosing_bases(prompt):
                bump(resolve_name(b.split(".")[-1]) or resolve_name(b), 1000)
                target = target or resolve_name(b.split(".")[-1])
        else:
            target = resolve_name(head)
            for part in chain[1:]:
                if target and target.startswith("file:"):
                    target = rs.top_decl(target[5:], part)
                elif target and target in cg.span:
                    mem = [m for m in rs.members(target) if split_id(m)[2].rsplit(".", 1)[-1] == part.lower()]
                    target = mem[0] if mem else target
            bump(target, 1000)
    # 2. names used before the cursor, nearer lines weigh more
    lines = prompt.splitlines()
    n = len(lines)
    for i, ln in enumerate(lines):
        if re.match(r"\s*(from|import)\s", ln):
            continue
        w = 1.0 / (1.0 + (n - 1 - i) / 8.0)
        for tok in set(IDENT.findall(ln)) - SKIP:
            e = resolve_name(tok)
            if e and e.startswith("file:"):
                bump(e, w)
                for m in re.finditer(re.escape(tok) + r"\.(\w+)", ln):
                    bump(rs.top_decl(e[5:], m.group(1)), 3 * w)
            else:
                bump(e, 3 * w)
    # 3. imported but not yet used: weak prior
    for e in set(alias.values()):
        bump(e, 0.2)
    # 4. graph edges: a class's bases inherit part of its score
    for e in (sorted(score, key=lambda x: -score[x])[:6] if edges else []):
        if e.startswith("class:") and e in cg.span:
            for b in await rs.bases(e):
                bump(b, 0.5 * score[e])
    cache: dict = {}
    frags = []
    for e in sorted(score, key=lambda x: (-score[x], x)):
        path = e[5:] if e.startswith("file:") else split_id(e)[1]
        if path == cur:
            continue
        if e.startswith("file:"):
            body = render_module(rs, path, repo, cache)
        elif e.startswith("class:"):
            body = render_class(rs, e, repo, cache)
        else:
            body = render_func(rs, e, repo, cache)
        frags.append((path, body))
    info = {"resolved_imports": len(alias), "scored": len(score), "receiver": ".".join(chain),
            "target": target or ""}
    return pack(frags, budget), info


# ---------- per-task driver ----------

GRAPH_SHARE = 0.5  # frozen on dev100 (eval/PREREG_CCEVAL.md change log); never tuned on test


def vector_blocks(task: dict) -> list[str]:
    return [f"# the below code fragment can be found in:\n# {c['filename']}\n"
            + "".join("# " + x + "\n" for x in c["retrieved_chunk"].splitlines()) + "\n"
            for c in task["vector_list"]]


def hybrid(graph_text: str, task: dict, budget: int) -> str:
    """Graph definitions take up to GRAPH_SHARE of the budget; the official vector chunks, in released order,
    fill the rest. Same total budget as the vector arm."""
    if ntok(HEAD) > budget:  # never hit in the scored runs (smallest budget is 194 tokens)
        return ""
    out = ""
    for ln in graph_text.splitlines(keepends=True):
        if ntok(out + ln) > int(budget * GRAPH_SHARE):
            break
        out += ln
    if not out.strip() or out.strip() == HEAD.strip():
        out = HEAD
    for blk in vector_blocks(task):
        for ln in blk.splitlines(keepends=True):
            if ntok(out + ln) > budget:
                return out
            out += ln
    return out


def git(repo: Path, *a: str) -> None:
    subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True)


def proxy(gt: str, ctx: str) -> float | None:
    ids = [t for t in set(IDENT.findall(gt)) - SKIP]
    if not ids:
        return None
    return sum(1 for t in ids if re.search(r"\b" + re.escape(t) + r"\b", ctx)) / len(ids)


async def main(part: str, store: str = "sqlite", limit: int | None = None, edges: bool = True) -> None:
    tasks = load_tasks()
    ids = json.loads((DATA / ("dev100.json" if part == "dev" else "test400.json")).read_text(encoding="utf-8"))
    if limit:
        ids = ids[:limit]
    out_dir = OUT / (f"ctx_{part}" + ("" if store == "sqlite" else f"_{store}") + ("" if edges else "_noedges"))
    out_dir.mkdir(parents=True, exist_ok=True)
    by_repo: dict[str, list[str]] = {}
    for t in ids:
        by_repo.setdefault(tasks[t]["meta"]["repository"], []).append(t)
    done = 0
    (ROOT / "data" / "cceval_db").mkdir(parents=True, exist_ok=True)
    for name in sorted(by_repo, reverse=os.environ.get("CC_REVERSE") == "1"):  # order only; output identical
        repo = REPOS / name
        sha = name.rsplit("-", 1)[1]
        ns = "cc_" + re.sub(r"[^a-z0-9]", "_", name.lower())
        g = open_graph(store, namespace=ns if store != "sqlite" else "cceval", sqlite_file=f"cceval_db/{name}.sqlite")
        try:
            for tid in by_repo[name]:
                dest = out_dir / (tid.replace("/", "__") + ".json")
                done += 1
                if dest.exists():
                    continue
                t0 = time.perf_counter()
                task = tasks[tid]
                git(repo, "checkout", "-q", "-f", sha)
                cur = repo / task["meta"]["file"]
                if cur.exists():
                    cur.unlink()  # the current file is never indexed
                await g.initialize()
                if store == "sqlite":
                    g.store._conn.execute("PRAGMA synchronous = NORMAL")
                    async with g.store.transaction():
                        await g.code.index(str(repo), languages=["python"], limits={"files": 3000})
                else:
                    await g.code.index(str(repo), languages=["python"], limits={"files": 3000})
                t_idx = time.perf_counter() - t0
                cg = CodeGraph(g)
                await cg.load()
                budget = ntok(task["vector"])
                t1 = time.perf_counter()
                ctx, info = await graph_context(cg, repo, task, budget, edges=edges)
                t_ret = time.perf_counter() - t1
                git(repo, "checkout", "-q", "-f", sha)
                both = hybrid(ctx, task, budget)
                rec = {"task_id": tid, "graph_only": ctx, "headsup": both, "budget": budget,
                       "tokens": ntok(both), "graph_tokens": ntok(ctx), "info": info,
                       "seconds": {"index": round(t_idx, 2), "retrieve": round(t_ret, 3)}}
                if part == "dev":
                    rec["proxy"] = {"vector": proxy(task["groundtruth"], task["vector"]),
                                    "graph_only": proxy(task["groundtruth"], ctx),
                                    "headsup": proxy(task["groundtruth"], both)}
                dest.write_text(json.dumps(rec), encoding="utf-8")
                print(f"{done}/{len(ids)} {tid} tok={rec['tokens']}/{budget} recv={info['receiver']} "
                      f"target={info['target']} idx={t_idx:.1f}s ret={t_ret:.2f}s "
                      + (f"proxy v={rec['proxy']['vector']} h={rec['proxy']['headsup']}" if part == "dev" else ""),
                      flush=True)
        finally:
            await g.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=["dev", "test"], required=True)
    ap.add_argument("--store", choices=["sqlite", "hydradb"], default="sqlite")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--no-edges", action="store_true", help="ablation: skip the EXTENDS traversal step")
    a = ap.parse_args()
    asyncio.run(main(a.part, a.store, a.limit, edges=not a.no_edges))
