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
import run_swebench  # noqa: E402
import sgloc  # noqa: E402

SPLIT = {"repo": "django"}  # set in main(); "sgloc" switches to SelfGraph's own repo (Layer 5)


def instances(split):
    return sgloc.instances() if split == "sgloc" else run_swebench.instances(split)


def checkout(sha, wt):
    return sgloc.checkout(sha, wt) if SPLIT["repo"] == "selfgraph" else run_swebench.checkout(sha, wt)


def ignore():
    return sgloc.IGNORE if SPLIT["repo"] == "selfgraph" else run_swebench.IGNORE

from headsup.codegraph import CodeGraph, split_id  # noqa: E402
from headsup.store import open_graph  # noqa: E402

OUT = ROOT / "eval" / "layer4"
EMB_CACHE = ROOT / "data" / "emb_cache"
EMB_CACHE.mkdir(parents=True, exist_ok=True)
SHARES = (0.33, 0.5, 0.67)  # candidate graph shares, built on dev only
FROZEN_SHARE = json.loads((ROOT / "eval" / "layer4" / "share.json").read_text())["chosen"] if (ROOT / "eval" / "layer4" / "share.json").exists() else None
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
        self.cache: dict[tuple, tuple] = {}  # (path, blob) -> (units, rendered texts, matrix, lines)
        self.tok_cache: dict[tuple, list] = {}  # (path, blob) -> BM25 tokens per unit

    def load(self, path: str, blob: str):
        ck = (path, blob)
        if ck not in self.cache:
            text = (self.wt / path).read_text(encoding="utf-8", errors="replace")
            lines = text.splitlines()
            us = [u for u in units(path, text) if u.b >= u.a]
            texts = [render(u, lines) for u in us]
            if not texts:  # empty file, e.g. a blank __init__.py
                self.cache[ck] = ([], [], self.np.zeros((0, 384), dtype="float32"), text)
                return self.cache[ck]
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
            self.cache[ck] = (us, texts, m, text)
        return self.cache[ck]

    def build(self, blobs: dict[str, str]):
        self.cur_units, self.cur_texts, mats, self.cur_src, toks = [], [], [], {}, []
        self.by_path: dict[str, list[int]] = {}
        for p in sorted(blobs):
            us, texts, m, text = self.load(p, blobs[p])
            if (p, blobs[p]) not in self.tok_cache:
                self.tok_cache[(p, blobs[p])] = [tokenize(t) for t in texts]
            start = len(self.cur_units)
            self.by_path[p] = list(range(start, start + len(us)))
            self.cur_units += us
            self.cur_texts += texts
            toks += self.tok_cache[(p, blobs[p])]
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
VERB = {"CALLS": "calls", "CONSTRUCTS": "constructs", "EXTENDS": "extends"}


def live_unit(cg: CodeGraph, corpus: Corpus, eid: str) -> int | None:
    """The snapshot unit for a graph entity, or None when the entity does not exist in this checkout.

    The graph is updated in place from commit to commit, so an entity is used only if the checked-out file
    has a unit with the same qualified name at the entity's line (guards against retired declarations).
    """
    if eid.startswith("file:") or eid not in cg.span:
        return None
    path, qual = split_id(eid)[1], split_id(eid)[2]
    if path not in corpus.cur_src:
        return None
    i = corpus.unit_at(path, cg.span[eid][0])
    if i is None:
        return None
    uq = corpus.cur_units[i].qual.lower()
    return i if (uq == qual or uq.endswith("." + qual) or qual.endswith("." + uq)) else None


def entity_at(cg: CodeGraph, path: str, line: int) -> str | None:
    best = None
    for e in sorted(cg.by_file.get(path, ())):
        if e.startswith(("file:", "class:")) or e not in cg.span:
            continue
        a, b = cg.span[e][0], cg.span[e][1]
        if a <= line <= b and (best is None or (b - a) < (cg.span[best][1] - cg.span[best][0])):
            best = e
    return best


async def anchors(cg: CodeGraph, corpus: Corpus, issue: str) -> list[tuple[int, str | None, str]]:
    """(unit index, graph entity id or None, why) in a deterministic priority order."""
    out, seen = [], set()
    files = set(corpus.cur_src)
    for m in FRAME.finditer(issue):
        raw, line = m.group(1).replace("\\", "/"), int(m.group(2))
        if SPLIT["repo"] == "selfgraph":
            path = sgloc.frame_path(raw)
        else:
            cut = raw.rfind("django/")
            path = raw[cut:] if cut >= 0 else raw
        if path in files:
            i = corpus.unit_at(path, line)
            if i is not None and i not in seen:
                eid = entity_at(cg, path, line)
                seen.add(i)
                out.append((i, eid if eid and live_unit(cg, corpus, eid) == i else None, "traceback frame"))
    seeds = await cg.seeds(issue, prose_names=True)
    named = sorted(k for k, src in seeds.ids.items() if src != "search")
    searched = [k for k, src in seeds.ids.items() if src == "search"]  # kept in search rank order
    for eid in named + searched:
        i = live_unit(cg, corpus, eid)
        if i is None or i in seen:
            continue
        seen.add(i)
        out.append((i, eid, "named in the issue" if seeds.ids[eid] != "search" else "entity search"))
    return out[:10]


EDGE_CACHE: dict[tuple[int, str], list] = {}


async def edges_of(cg: CodeGraph, corpus: Corpus, eid: str) -> list[tuple[str, str, str]]:
    """(text, other entity id, type) for typed 1-hop CALLS/CONSTRUCTS/EXTENDS edges in both directions,
    each rendered with its real type and direction, only to entities present in this checkout."""
    key = (id(cg), eid)
    if key in EDGE_CACHE:
        return EDGE_CACHE[key]
    out = []
    try:
        res = await cg.g.neighbors(eid, depth=1, direction="both", types=list(VERB), limit=80)
        rels = res.relations
    except Exception:
        rels = []
    for r in sorted(rels, key=lambda r: (r.type, r.from_entity, r.to_entity)):
        if r.type not in VERB or eid not in (r.from_entity, r.to_entity):
            continue
        other = r.to_entity if r.from_entity == eid else r.from_entity
        if other == eid or live_unit(cg, corpus, other) is None:
            continue
        text = f"{cg.short(r.from_entity)} {VERB[r.type]} {cg.short(r.to_entity)}"
        out.append((text, other, r.type))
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
    top = max(float(q_bm.max()) if len(q_bm) else 0.0, 1e-9)
    neighbour: dict[int, tuple[float, str]] = {}
    info = {"anchors": len(anc), "anchors_shown": 0, "edges_shown": 0, "neighbours_shown": 0}
    for i, eid, why in anc:
        extra, shown_edges = "", 0
        if with_edges and eid:
            lines = []
            for text, other, _ in await edges_of(cg, corpus, eid):
                op = split_id(other)[1]
                a = cg.span[other][0]
                lines.append(f"  {text}  ({op}:{a})")
                j = live_unit(cg, corpus, other)
                if j is not None and j not in neighbour:
                    cross = 1.0 if op != corpus.cur_units[i].path else 0.0
                    neighbour[j] = (cross + float(q_bm[j]) / (1.0 + top), text)
            if lines:
                shown_edges = min(len(lines), 12)
                more = f"\n  ... {len(lines) - 12} more edges" if len(lines) > 12 else ""
                extra = "## graph edges\n" + "\n".join(lines[:12]) + more
        if add_unit(pk, corpus, i, extra=f"(why shown: {why})" + ("\n" + extra if extra else ""), limit=gcap):
            info["anchors_shown"] += 1
            info["edges_shown"] += shown_edges
    if with_edges:
        for j, (score, rel) in sorted(neighbour.items(), key=lambda kv: (-kv[1][0], kv[0])):
            if add_unit(pk, corpus, j, extra=f"(why shown: graph edge, {rel})", limit=gcap):
                info["neighbours_shown"] += 1
    vector_fill(pk, corpus, order)
    return pk, info


async def build_v2_arm(cg: CodeGraph, corpus: Corpus, issue: str, anc, order: list[int], budget: int,
                       annotate: bool) -> tuple[Packer, dict]:
    """HeadsUp v2 (eval/PREREG_V2.md): the graph re-ranks the vector order instead of taking a fixed share.

    Graph rank: anchors, then 1-hop neighbours of anchors, then 1-hop neighbours of the top-5 vector units
    (each neighbour list by BM25 relevance). Final order: RRF(vector rank, graph rank), k=60. With `annotate`,
    each shown unit that is a graph entity carries one line naming what it calls and what calls it.
    """
    K = 60
    q_bm = corpus.bm25_scores(issue)
    vrank = {i: r for r, i in enumerate(order)}

    def unit_entity(i: int) -> str | None:
        u = corpus.cur_units[i]
        if u.kind == "module":
            return None
        e = entity_at(cg, u.path, u.a) or entity_at(cg, u.path, u.b)
        return e if e and live_unit(cg, corpus, e) == i else None

    async def hop(i: int, eid: str | None) -> list[int]:
        eid = eid or unit_entity(i)
        if not eid:
            return []
        js = {live_unit(cg, corpus, other) for _, other, _ in await edges_of(cg, corpus, eid)}
        return sorted((j for j in js if j is not None), key=lambda j: (-float(q_bm[j]), j))

    glist: list[int] = []
    for i, _, _ in anc:
        if i not in glist:
            glist.append(i)
    for i, eid, _ in anc:
        for j in await hop(i, eid):
            if j not in glist:
                glist.append(j)
    for i in order[:5]:
        for j in await hop(i, None):
            if j not in glist:
                glist.append(j)
    grank = {i: r for r, i in enumerate(glist)}
    cand = set(vrank) | set(grank)
    fused = sorted(cand, key=lambda i: (-(1 / (K + vrank[i]) if i in vrank else 0) - (1 / (K + grank[i]) if i in grank else 0), i))
    pk = Packer(budget)
    files = []
    for i in fused:
        if corpus.cur_units[i].path not in files:
            files.append(corpus.cur_units[i].path)
        if len(files) >= SKELETON_FILES:
            break
    add_skeletons(pk, corpus, files)
    info = {"graph_ranked": len(glist), "annotated": 0}
    for i in fused:
        if pk.budget - pk.used < 60:
            break
        extra = ""
        if annotate:
            eid = unit_entity(i)
            if eid:
                es = await edges_of(cg, corpus, eid)
                outs = sorted({cg.short(o) for t, o, _ in es if t.startswith(cg.short(eid) + " ")})[:4]
                ins = sorted({cg.short(o) for t, o, _ in es if not t.startswith(cg.short(eid) + " ")})[:4]
                if outs or ins:
                    extra = "# graph:" + (f" uses {', '.join(outs)};" if outs else "") + (f" used by {', '.join(ins)}" if ins else "")
        if add_unit(pk, corpus, i, extra=extra) and extra:
            info["annotated"] += 1
    return pk, info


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


async def main(split: str, store: str, limit: int | None, budget: int, share: float, shard: str = "0/1",
               v2: bool = False, ids: str | None = None) -> None:
    tag = f"{split}_{store}" + ("_v2" if v2 else "")
    in_dir, gold_dir = OUT / f"inputs_{tag}", OUT / f"gold_{tag}"
    in_dir.mkdir(parents=True, exist_ok=True)
    gold_dir.mkdir(parents=True, exist_ok=True)
    k, n_sh = (int(x) for x in shard.split("/"))
    sfx = "" if k == 0 else f"-s{k}"  # shard 0 keeps the original worktree and graph file
    wt = ROOT / "vendor" / f"ctx-wt-{split}{'-v2' if v2 else ''}{sfx}"
    SPLIT["repo"] = "selfgraph" if split == "sgloc" else "django"
    insts = sorted(instances(split), key=lambda r: (r["created_at"], r["instance_id"]))
    if limit:
        insts = insts[:limit]
    if ids:
        keep = set(json.loads(Path(ids).read_text(encoding="utf-8")) if ids.endswith(".json") and not ":" in Path(ids).name else [])
        if ids.endswith("v2_split.json"):
            keep = set(json.loads(Path(ids).read_text(encoding="utf-8"))[V2_PART])
        insts = [r for r in insts if r["instance_id"] in keep]
    insts = insts[k::n_sh]  # shards only split the work; every context is built the same way
    corpus = Corpus(wt)
    g = open_graph(store, namespace=f"ctx_{split}", sqlite_file=f"ctx_{split}{'_v2' if v2 else ''}{sfx}.sqlite")
    try:
        for n, inst in enumerate(insts, 1):
            dest = in_dir / f"{inst['instance_id']}.json"
            if dest.exists():
                continue
            t0 = time.perf_counter()
            blobs = checkout(inst["base_commit"], wt)
            if store == "sqlite":
                # One SQLite transaction per index run (SQLite joins an open transaction; the written graph is the
                # same, only commits are grouped) and relaxed fsync for this rebuildable evaluation database.
                await g.initialize()
                g.store._conn.execute("PRAGMA synchronous = NORMAL")
                async with g.store.transaction():
                    await g.code.index(str(wt), languages=["python"], ignore=ignore(), limits={"files": 3000})
            else:
                await g.code.index(str(wt), languages=["python"], ignore=ignore(), limits={"files": 3000})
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
            for s in (() if v2 else (SHARES if split == "dev" or FROZEN_SHARE is None else (FROZEN_SHARE,))):
                t = time.perf_counter()
                ph, hinfo = await build_graph_arm(cg, corpus, issue, anc, order, budget, s, with_edges=True)
                t_graph = time.perf_counter() - t
                pn, _ = await build_graph_arm(cg, corpus, issue, anc, order, budget, s, with_edges=False)
                contexts[f"headsup@{s}"], contexts[f"no_edges@{s}"] = ph.text(), pn.text()
                packers[f"headsup@{s}"], packers[f"no_edges@{s}"] = ph, pn
            if v2:
                t = time.perf_counter()
                pa, hinfo = await build_v2_arm(cg, corpus, issue, anc, order, budget, annotate=True)
                t_graph = time.perf_counter() - t
                pb, _ = await build_v2_arm(cg, corpus, issue, anc, order, budget, annotate=False)
                contexts["headsup_v2"], contexts["headsup_v2_plain"] = pa.text(), pb.text()
                packers["headsup_v2"], packers["headsup_v2_plain"] = pa, pb
            gold = gold_scopes(wt, inst["patch"])
            dest.write_text(json.dumps({"instance_id": inst["instance_id"], "issue": issue, "contexts": contexts}),
                            encoding="utf-8")
            pres = {a: presence(p, corpus, gold) for a, p in packers.items()}
            (gold_dir / f"{inst['instance_id']}.json").write_text(json.dumps({
                "instance_id": inst["instance_id"], "gold_files": inst["gold"], "gold_scopes": gold,
                "presence": pres, "graph_info": hinfo,
                "seconds": {"index": round(t_index, 1), "vector": round(t_vec, 2), "graph": round(t_graph, 2)},
            }), encoding="utf-8")
            pr = " ".join(f"{a}={v['gold_functions_present']}/{v['gold_functions']}" for a, v in pres.items())
            print(f"{n}/{len(insts)} {inst['instance_id']} anchors={len(anc)} edges_shown={hinfo.get('edges_shown')} "
                  f"gold-fn-present {pr} idx={t_index:.0f}s load={t_load:.0f}s build={t_build:.0f}s "
                  f"vec={t_vec:.0f}s graph={t_graph:.0f}s total={time.perf_counter() - t0:.0f}s", flush=True)
    finally:
        await g.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev", "lite", "sgloc"])
    ap.add_argument("--store", default="sqlite", choices=["sqlite", "hydradb"])
    ap.add_argument("--limit", type=int)
    ap.add_argument("--budget", type=int, default=BUDGET)
    ap.add_argument("--graph-share", type=float, default=0.5)
    ap.add_argument("--shard", default="0/1", help="k/n: build every n-th instance starting at k, own graph file")
    ap.add_argument("--v2", action="store_true", help="build vector + HeadsUp v2 arms (eval/PREREG_V2.md)")
    ap.add_argument("--part", choices=["dev", "heldout"], help="with --v2: which half of data/sgloc/v2_split.json")
    a = ap.parse_args()
    V2_PART = a.part
    asyncio.run(main(a.split, a.store, a.limit, a.budget, a.graph_share, a.shard, a.v2,
                     str(ROOT / "data" / "sgloc" / "v2_split.json") if a.part else None))
