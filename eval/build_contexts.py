"""Layer 4, step 1: equal-token-budget contexts per SWE-bench instance (no LLM). Protocol: PREREG_LAYER4.md

  python eval/build_contexts.py --split dev|lite [--store sqlite|hydradb] [--limit N] [--graph-share 0.5]

Every arm packs the same kinds of blocks, rendered by the same code (eval/astunits.py):
  ## declarations in <file>         (skeleton, from Python's ast)
  # <path>:<a>-<b> <qualname>       (a function/method/class header/module block, verbatim source)
Arms differ only in WHICH blocks they choose, under one token budget (o200k_base):
  vector   : skeletons of its top 3 files, then units by hybrid rank (BM25 + bge-small, RRF k=60)
  headsup  : skeletons of anchor files; anchor units (traceback frames, names in the issue, entity search)
             with their typed graph edges; 1-hop neighbour units over CALLS/CONSTRUCTS/EXTENDS; then the
             vector ranking fills the rest. Graph part capped at --graph-share of the budget.
  no_edges : same anchors, units and skeletons as headsup, no edges and no neighbours; vector fills the rest.
Inputs (what the LLM may see) and gold (what grading uses) go to separate files.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

import tiktoken  # noqa: E402
from astunits import render, scope_at, skeleton, units  # noqa: E402
from run_layer1 import rank_from_scores, rrf, tokenize  # noqa: E402
from run_swebench import IGNORE, checkout, instances  # noqa: E402

from headsup.codegraph import CodeGraph, split_id  # noqa: E402
from headsup.store import open_graph  # noqa: E402

OUT = ROOT / "eval" / "layer4"
EMB_CACHE = ROOT / "data" / "emb_cache"
EMB_CACHE.mkdir(parents=True, exist_ok=True)
SHARES = (0.33, 0.5, 0.67)  # graph share of the budget; one is chosen on dev and frozen before Lite inference
ENC = tiktoken.get_encoding("o200k_base")
BUDGET = 8000
SKELETON_FILES = 3
SKELETON_CAP = 40
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
FRAME = re.compile(r'File "([^"]+\.py)", line (\d+)')


def ntok(s: str) -> int:
    return len(ENC.encode(s, disallowed_special=()))


# ---------------- gold (ast, independent of SelfGraph) ----------------
def changed_old_lines(patch: str) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    cur, old = None, 0
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            cur = line.split(" b/", 1)[1]
            out.setdefault(cur, [])
            continue
        m = HUNK.match(line)
        if m:
            old = int(m.group(1))
            continue
        if cur is None or line.startswith(("---", "+++")):
            continue
        if line.startswith("-"):
            out[cur].append(old)
            old += 1
        elif line.startswith("+"):
            out[cur].append(max(old - 1, 1))  # an insertion belongs to the scope of the line before it
        elif line.startswith(" "):
            old += 1
    return out


def gold_scopes(wt: Path, patch: str) -> dict[str, list[dict]]:
    out = {}
    for path, lines in changed_old_lines(patch).items():
        f = wt / path
        text = f.read_text(encoding="utf-8", errors="replace") if f.exists() else ""
        seen = {}
        for ln in lines:
            q, kind = scope_at(text, ln)
            seen[q] = kind
        out[path] = [{"qual": q, "kind": k} for q, k in sorted(seen.items())]
    return out


# ---------------- unit corpus and vector ranking ----------------
class Corpus:
    def __init__(self, wt: Path):
        import numpy as np
        from fastembed import TextEmbedding

        self.wt, self.np = wt, np
        self.model = TextEmbedding("BAAI/bge-small-en-v1.5")
        self.cache: dict[str, tuple] = {}  # blob -> (units, rendered texts, matrix, lines)
        self.tok_cache: dict[str, list] = {}  # blob -> BM25 tokens per unit

    def load(self, path: str, blob: str):
        if blob not in self.cache:
            text = (self.wt / path).read_text(encoding="utf-8", errors="replace")
            lines = text.splitlines()
            us = [u for u in units(path, text) if u.b >= u.a]
            texts = [render(u, lines) for u in us]
            if not texts:  # empty file, e.g. a blank __init__.py
                self.cache[blob] = ([], [], self.np.zeros((0, 384), dtype="float32"), text)
                return self.cache[blob]
            # bge-small reads at most 512 tokens per passage; the BM25 side sees the whole unit.
            # Disk cache keyed by blob + unit layout, shared by every split and rerun.
            key = hashlib.sha1((blob + "\n" + "|".join(t[:200] for t in texts)).encode()).hexdigest()
            cf = EMB_CACHE / f"{key}.npy"
            if cf.exists():
                m = self.np.load(cf)
            else:
                m = self.np.array(list(self.model.passage_embed(texts, batch_size=64)), dtype="float32")
                m /= self.np.linalg.norm(m, axis=1, keepdims=True)
                tmp = cf.with_suffix(f".{os.getpid()}.tmp.npy")
                self.np.save(tmp, m)
                os.replace(tmp, cf)
            self.cache[blob] = (us, texts, m, text)
        return self.cache[blob]

    def build(self, blobs: dict[str, str]):
        self.cur_units, self.cur_texts, mats, self.cur_src, toks = [], [], [], {}, []
        self.by_path: dict[str, list[int]] = {}
        for p in sorted(blobs):
            us, texts, m, text = self.load(p, blobs[p])
            if blobs[p] not in self.tok_cache:
                self.tok_cache[blobs[p]] = [tokenize(t) for t in texts]
            start = len(self.cur_units)
            self.by_path[p] = list(range(start, start + len(us)))
            self.cur_units += us
            self.cur_texts += texts
            toks += self.tok_cache[blobs[p]]
            mats.append(m)
            self.cur_src[p] = text
        self.cur_mat = self.np.vstack(mats)
        from rank_bm25 import BM25Okapi

        self.bm = BM25Okapi(toks)
        self._bm_cache: dict[str, object] = {}

    def bm25_scores(self, query: str):
        if query not in self._bm_cache:
            self._bm_cache[query] = self.bm.get_scores(tokenize(query))
        return self._bm_cache[query]

    def ranked(self, query: str) -> list[int]:
        np = self.np
        q = np.array(list(self.model.query_embed([query])))[0]
        q /= np.linalg.norm(q)
        ids = list(range(len(self.cur_units)))
        s_de = dict(zip(ids, (self.cur_mat @ q).tolist()))
        s_bm = dict(zip(ids, self.bm25_scores(query)))
        return rrf(rank_from_scores(ids, s_bm), rank_from_scores(ids, s_de))

    def unit_at(self, path: str, line: int) -> int | None:
        best = None
        cand = self.by_path.get(path, [])
        for i in cand:
            u = self.cur_units[i]
            if u.a <= line <= u.b and u.kind != "class_header":
                if best is None or (u.b - u.a) < (self.cur_units[best].b - self.cur_units[best].a):
                    best = i
        if best is None:
            for i in cand:
                u = self.cur_units[i]
                if u.a <= line <= u.b:
                    return i
        return best


class Packer:
    def __init__(self, budget: int):
        self.budget, self.used, self.blocks, self.units, self.skels = budget, 0, [], set(), set()

    def add(self, text: str, limit: int | None = None) -> bool:
        t = ntok(text) + 2
        if self.used + t > min(self.budget, limit or self.budget):
            return False
        self.blocks.append(text)
        self.used += t
        return True

    def text(self) -> str:
        return "\n\n".join(self.blocks)


def add_skeletons(pk: Packer, corpus: Corpus, files: list[str]) -> None:
    for p in files[:SKELETON_FILES]:
        if p in pk.skels or p not in corpus.cur_src:
            continue
        if pk.add(skeleton(p, corpus.cur_src[p], cap=SKELETON_CAP)):
            pk.skels.add(p)


def add_unit(pk: Packer, corpus: Corpus, i: int, extra: str = "", limit: int | None = None) -> bool:
    if i in pk.units:
        return False
    if pk.add(corpus.cur_texts[i] + (("\n" + extra) if extra else ""), limit):
        pk.units.add(i)
        return True
    return False


def vector_fill(pk: Packer, corpus: Corpus, order: list[int]) -> None:
    for i in order:
        if pk.budget - pk.used < 60:
            break
        add_unit(pk, corpus, i)


# ---------------- graph anchors and edges ----------------
async def anchors(cg: CodeGraph, corpus: Corpus, issue: str) -> list[tuple[int, str | None, str]]:
    """(unit index, graph entity id or None, why) in priority order."""
    out, seen = [], set()
    files = set(corpus.cur_src)
    for m in FRAME.finditer(issue):
        raw, line = m.group(1).replace("\\", "/"), int(m.group(2))
        cut = raw.rfind("django/")
        path = raw[cut:] if cut >= 0 else raw
        if path in files:
            i = corpus.unit_at(path, line)
            if i is not None and i not in seen:
                seen.add(i)
                out.append((i, None, "traceback frame"))
    seeds = await cg.seeds(issue, prose_names=True)
    ordered = [k for k, s in seeds.ids.items() if s != "search"] + [k for k, s in seeds.ids.items() if s == "search"]
    for eid in ordered:
        if eid.startswith("file:") or eid not in cg.span:
            continue
        path = split_id(eid)[1]
        if path not in files:
            continue
        i = corpus.unit_at(path, cg.span[eid][0])
        if i is None or i in seen:
            continue
        seen.add(i)
        out.append((i, eid, "named in the issue" if seeds.ids[eid] != "search" else "entity search"))
    return out[:10]


EDGE_CACHE: dict[tuple[int, str], list] = {}


async def edges_of(cg: CodeGraph, eid: str) -> list[tuple[str, str, str]]:
    """(direction word, other entity id, edge type) for 1-hop CALLS/CONSTRUCTS/EXTENDS, both ways."""
    key = (id(cg), eid)
    if key in EDGE_CACHE:
        return EDGE_CACHE[key]
    out = []
    for direction in ("in", "out"):
        try:
            res = await cg.g.neighbors(eid, depth=1, direction=direction, types=["CALLS", "CONSTRUCTS", "EXTENDS"],
                                       limit=40)
        except Exception:
            continue
        for nb in res.neighbors:
            other = nb.entity.id
            if other in cg.span:
                out.append((direction, other, ""))
    EDGE_CACHE[key] = out
    return out


async def build_graph_arm(cg: CodeGraph, corpus: Corpus, issue: str, anc, order: list[int], budget: int,
                          share: float, with_edges: bool) -> tuple[Packer, dict]:
    pk = Packer(budget)
    gcap = int(budget * share)
    anchor_files = []
    for i, _, _ in anc:
        p = corpus.cur_units[i].path
        if p not in anchor_files:
            anchor_files.append(p)
    add_skeletons(pk, corpus, anchor_files)
    q_bm = corpus.bm25_scores(issue)
    neighbour: dict[int, tuple[float, str]] = {}
    n_edges = 0
    for i, eid, why in anc:
        extra = ""
        if with_edges and eid:
            lines = []
            for direction, other, _ in await edges_of(cg, eid):
                op = split_id(other)[1]
                a = cg.span[other][0]
                rel = f"{cg.short(other)} calls {cg.short(eid)}" if direction == "in" else \
                      f"{cg.short(eid)} calls {cg.short(other)}"
                lines.append(f"  {rel}  ({op}:{a})")
                j = corpus.unit_at(op, a)
                if j is not None and j not in neighbour:
                    cross = 1.0 if op != corpus.cur_units[i].path else 0.0
                    neighbour[j] = (cross + float(q_bm[j]) / (1.0 + max(q_bm.max(), 1e-9)), rel)
            n_edges += len(lines)
            if lines:
                shown = lines[:12]
                more = f"\n  ... {len(lines) - 12} more edges" if len(lines) > 12 else ""
                extra = "## call graph\n" + "\n".join(shown) + more
        add_unit(pk, corpus, i, extra=f"(why shown: {why})" + ("\n" + extra if extra else ""), limit=gcap)
    if with_edges:
        for j, (score, rel) in sorted(neighbour.items(), key=lambda kv: (-kv[1][0], kv[0])):
            add_unit(pk, corpus, j, extra=f"(why shown: graph edge, {rel})", limit=gcap)
    vector_fill(pk, corpus, order)
    return pk, {"anchors": len(anc), "edges": n_edges, "neighbour_candidates": len(neighbour)}


def presence(pk: Packer, corpus: Corpus, gold: dict[str, list[dict]]) -> dict:
    shown = [corpus.cur_units[i] for i in pk.units]
    files = {u.path for u in shown}
    fn_total = fn_present = 0
    for path, scopes in gold.items():
        for s in scopes:
            if s["kind"] != "function":
                continue
            fn_total += 1
            if any(u.path == path and (u.qual == s["qual"] or u.qual.startswith(s["qual"] + ".")) for u in shown):
                fn_present += 1
    return {"gold_file_in_context": any(p in files for p in gold), "gold_file_skeleton": any(p in pk.skels for p in gold),
            "gold_functions": fn_total, "gold_functions_present": fn_present, "tokens": pk.used}


async def main(split: str, store: str, limit: int | None, budget: int, share: float) -> None:
    tag = f"{split}_{store}"
    in_dir, gold_dir = OUT / f"inputs_{tag}", OUT / f"gold_{tag}"
    in_dir.mkdir(parents=True, exist_ok=True)
    gold_dir.mkdir(parents=True, exist_ok=True)
    wt = ROOT / "vendor" / f"ctx-wt-{split}"
    insts = sorted(instances(split), key=lambda r: (r["created_at"], r["instance_id"]))
    if limit:
        insts = insts[:limit]
    corpus = Corpus(wt)
    g = open_graph(store, namespace=f"ctx_{split}", sqlite_file=f"ctx_{split}.sqlite")
    try:
        for n, inst in enumerate(insts, 1):
            dest = in_dir / f"{inst['instance_id']}.json"
            if dest.exists():
                continue
            t0 = time.perf_counter()
            blobs = checkout(inst["base_commit"], wt)
            await g.code.index(str(wt), languages=["python"], ignore=IGNORE, limits={"files": 3000})
            t_index = time.perf_counter() - t0
            t = time.perf_counter()
            cg = CodeGraph(g)
            await cg.load()
            t_load = time.perf_counter() - t
            t = time.perf_counter()
            corpus.build(blobs)
            t_build = time.perf_counter() - t
            issue = inst["problem_statement"]
            t = time.perf_counter()
            order = corpus.ranked(issue)
            vfiles = []
            for i in order:
                p = corpus.cur_units[i].path
                if p not in vfiles:
                    vfiles.append(p)
                if len(vfiles) >= SKELETON_FILES:
                    break
            pv = Packer(budget)
            add_skeletons(pv, corpus, vfiles)
            vector_fill(pv, corpus, order)
            t_vec = time.perf_counter() - t
            t = time.perf_counter()
            anc = await anchors(cg, corpus, issue)
            contexts = {"vector": pv.text()}
            packers = {"vector": pv}
            hinfo = {}
            t_graph = 0.0
            for s in SHARES:
                t = time.perf_counter()
                ph, hinfo = await build_graph_arm(cg, corpus, issue, anc, order, budget, s, with_edges=True)
                t_graph = time.perf_counter() - t
                pn, _ = await build_graph_arm(cg, corpus, issue, anc, order, budget, s, with_edges=False)
                contexts[f"headsup@{s}"], contexts[f"no_edges@{s}"] = ph.text(), pn.text()
                packers[f"headsup@{s}"], packers[f"no_edges@{s}"] = ph, pn
            gold = gold_scopes(wt, inst["patch"])
            dest.write_text(json.dumps({"instance_id": inst["instance_id"], "issue": issue, "contexts": contexts}),
                            encoding="utf-8")
            pres = {a: presence(p, corpus, gold) for a, p in packers.items()}
            (gold_dir / f"{inst['instance_id']}.json").write_text(json.dumps({
                "instance_id": inst["instance_id"], "gold_files": inst["gold"], "gold_scopes": gold,
                "presence": pres, "graph_info": hinfo,
                "seconds": {"index": round(t_index, 1), "vector": round(t_vec, 2), "graph": round(t_graph, 2)},
            }), encoding="utf-8")
            pr = " ".join(f"{a}={v['gold_functions_present']}/{v['gold_functions']}" for a, v in pres.items()
                          if a in ("vector", "headsup@0.5", "no_edges@0.5"))
            print(f"{n}/{len(insts)} {inst['instance_id']} anchors={len(anc)} edges={hinfo.get('edges')} "
                  f"gold-fn-present {pr} idx={t_index:.0f}s load={t_load:.0f}s build={t_build:.0f}s "
                  f"vec={t_vec:.0f}s graph={t_graph:.0f}s total={time.perf_counter() - t0:.0f}s", flush=True)
    finally:
        await g.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev", "lite"])
    ap.add_argument("--store", default="sqlite", choices=["sqlite", "hydradb"])
    ap.add_argument("--limit", type=int)
    ap.add_argument("--budget", type=int, default=BUDGET)
    ap.add_argument("--graph-share", type=float, default=0.5)
    a = ap.parse_args()
    asyncio.run(main(a.split, a.store, a.limit, a.budget, a.graph_share))
