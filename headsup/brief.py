"""Pre-flight briefing: task text -> code seeds -> walk -> in-flight changes that reach the task.

Deterministic: no LLM at query time. Every item carries the graph path that explains it.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .codegraph import CodeGraph, split_id
from .prs import touched_names


@dataclass
class Change:
    """A change by someone else: merged recently or still open."""

    key: str
    title: str
    patch: str
    team: str = "unknown team"
    author: str = ""
    state: str = "open"  # open | merged
    when: str = ""
    body: str = ""
    targets: dict[str, set[str]] | None = None  # file -> touched entity ids, read from the graph's TOUCHES edges
    entity_id: str = ""  # the Change entity in the graph, when the change came from it


@dataclass
class Item:
    change: Change
    score: float
    files: list[str]
    symbols: list[str]
    why: list[str] = field(default_factory=list)
    tier: int = 2  # 0 edits a symbol the task names, 1 edits a symbol within 2 hops, 2 weaker
    label: str = ""  # one honest phrase for how this change reaches the task (shown in the UI)


@dataclass
class Briefing:
    task: str
    seeds: list[str]
    unresolved: list[str]
    items: list[Item]
    suppressed: list[tuple[str, str]]
    seconds: float

    def render(self, max_items: int = 5) -> str:
        lines = [f"HeadsUp pre-flight for: {self.task[:120]}"]
        if not self.items:
            lines.append("No recent or in-flight change by another team reaches the code this task touches.")
        for i, it in enumerate(self.items[:max_items], 1):
            c = it.change
            lines.append(
                f"{i}. [{c.state}{', ' + c.when[:10] if c.when else ''}] {c.team}: {c.title} "
                f"({c.key}{', ' + c.author if c.author else ''})"
            )
            if it.symbols:
                lines.append(f"   changes: {', '.join(it.symbols[:4])}")
            lines.append(f"   files: {', '.join(it.files[:3])}")
            if it.why:
                lines.append(f"   why it reaches your task: {' -> '.join(it.why)}")
            lines.append("   action: read this change before you edit, or ask its owner.")
        if self.suppressed:
            lines.append(f"Suppressed {len(self.suppressed)} weaker matches (scores below threshold).")
        if self.unresolved:
            lines.append(f"Not found in the code graph: {', '.join(self.unresolved[:6])}")
        return "\n".join(lines)


async def _why(cg: CodeGraph, seed_ids: list[str], flat: set[str], named: set[str],
               seed_files: set[str], files: list[str]) -> tuple[str, list[str]]:
    """(label, explanation) that states only what the graph actually shows for this change."""
    syms = [s for s in seed_ids if s in flat and s in named and not s.startswith("file:")]
    if syms:
        return "edits a symbol your task names", [f"your task names {cg.short(syms[0])}, and this change edits it"]
    named_files = [s for s in seed_ids if s in flat and s in named and s.startswith("file:")]
    if named_files:
        return "edits a file your task names", [
            f"your task names {split_id(named_files[0])[1]}, and this change edits that file"]
    targets = {i for i in flat if not i.startswith("file:")}
    best: list[str] = []
    for s in seed_ids[:6]:
        if s.startswith("file:"):
            continue
        cand = sorted(targets)[:6]
        if cg.adj is not None:  # in memory: one breadth-first search per seed covers every target
            paths = cg.shortest_paths(s, set(cand))
            for t in cand:
                if t == s:  # the seed is itself a changed symbol: a direct match, never replaced by a path
                    names = [cg.short(s)]
                    if not best or len(names) < len(best):
                        best = names
                elif t in paths:
                    names = [cg.short(x) for x in paths[t]]
                    if not best or len(names) < len(best):
                        best = names
            continue
        for t in cand:  # fallback: one find_path query per (seed, target) pair
            try:
                p = await cg.g.find_path(s, t, max_depth=3, types=["CALLS", "CONSTRUCTS", "EXTENDS"])
            except Exception:
                continue
            if p.found:
                names = [cg.short(s)] + [cg.short(st.entity.id) for st in p.steps]
                if not best or len(names) < len(best):
                    best = names
    if len(best) > 1:
        return f"reached in {len(best) - 1} call step{'s' if len(best) > 2 else ''}", best
    hit = [s for s in seed_ids if s in targets]
    if hit:
        return "edits code that matches your task", [f"{cg.short(hit[0])} matches your task text, and this change edits it"]
    shared = sorted(set(files) & seed_files)
    if shared:
        return "same file as your task's code", [f"edits {shared[0]}, which holds code your task maps to"]
    return "weak link", ["near your task's code in the graph, but no call path of 3 steps or fewer was found"]


_V2_CACHE: dict = {}


async def _v2_order(cg: CodeGraph, task: str, scored: list[Item]) -> list[Item]:
    """Order items by the evaluated v2 ranking (headsup/rank.py): BM25 + dense + graph, fused by RRF."""
    from .rank import V2Ranker, change_doc

    key = tuple(it.change.key for it in scored)
    if key not in _V2_CACHE:
        _V2_CACHE.clear()
        _V2_CACHE[key] = V2Ranker({i: change_doc(it.change.title, it.change.body, it.change.patch)
                                   for i, it in enumerate(scored)})
    touched = {i: (it.change.targets if it.change.targets is not None
                   else cg.touched_entities(touched_names(it.change.patch))) for i, it in enumerate(scored)}
    order = await _V2_CACHE[key].rank(cg, task, range(len(scored)), touched, prose_names=True)
    return [scored[i] for i in order]


async def brief(cg: CodeGraph, task: str, changes: list[Change], max_items: int = 5,
                min_score: float = 0.5, traverse: bool = True, ranking: str = "graph") -> Briefing:
    """ranking="graph" (default) sorts by graph tier and score; ranking="v2" uses the held-out winner from Layer 1."""
    t0 = time.perf_counter()
    seeds = await cg.seeds(task, prose_names=True)
    # Named seeds first, so explanations start from what the task actually mentions.
    seed_ids = sorted(seeds.ids, key=lambda i: (seeds.ids[i] == "search", i))
    seed_files = {split_id(i)[1] for i in seed_ids}
    dist = await cg.walk(seed_ids, traverse=traverse)
    named = {i for i, src in seeds.ids.items() if src != "search"}  # seeds the task text names outright
    scored: list[Item] = []
    for ch in changes:
        touched = ch.targets if ch.targets is not None else cg.touched_entities(touched_names(ch.patch))
        sc = cg.score(touched, dist, seed_files)
        flat = {i for ids in touched.values() for i in ids}
        # Tier 0: the change edits a symbol the task names. Tier 1: it edits a symbol the walk reached.
        tier = 0 if flat & named else (1 if any(dist.get(i, 9) <= 2 and not i.startswith("file:") for i in flat) else 2)
        syms = sorted({cg.short(i) for i in flat if not i.startswith("file:")})
        it = Item(ch, sc, sorted(touched), syms)
        it.tier = tier
        scored.append(it)
    if ranking == "v2" and scored:
        scored = await _v2_order(cg, task, scored)
        keep = scored[:max_items]
    else:
        scored.sort(key=lambda it: (it.tier, -it.score, it.change.key))
        keep = [it for it in scored if it.score >= min_score][:max_items]
    suppressed = [(it.change.key, f"{it.score:.2f}") for it in scored if it.score > 0 and it not in keep]
    for it in keep:
        src = it.change.targets if it.change.targets is not None else cg.touched_entities(touched_names(it.change.patch))
        flat = {i for ids in src.values() for i in ids}
        it.label, it.why = await _why(cg, seed_ids, flat, named, seed_files, it.files)
    return Briefing(task, seed_ids, seeds.unresolved, keep, suppressed, time.perf_counter() - t0)
