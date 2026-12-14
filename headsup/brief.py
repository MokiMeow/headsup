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


@dataclass
class Item:
    change: Change
    score: float
    files: list[str]
    symbols: list[str]
    why: list[str] = field(default_factory=list)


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
                f"{i}. [{c.state}] {c.team}: {c.title} ({c.key}{', ' + c.author if c.author else ''})"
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


async def _why(cg: CodeGraph, seed_ids: list[str], targets: set[str]) -> list[str]:
    """Shortest seed->target path over code relations, as readable names."""
    best: list[str] = []
    for s in seed_ids[:6]:
        if s.startswith("file:"):
            continue
        for t in list(targets)[:6]:
            if s == t:
                return [cg.short(s)]
            try:
                p = await cg.g.find_path(s, t, max_depth=3, types=["CALLS", "CONSTRUCTS", "EXTENDS", "CONTAINS"])
            except Exception:
                continue
            if p.found:
                names = [cg.short(s)] + [cg.short(st.entity.id) for st in p.steps]
                if not best or len(names) < len(best):
                    best = names
    return best


async def brief(cg: CodeGraph, task: str, changes: list[Change], max_items: int = 5,
                min_score: float = 0.5, traverse: bool = True) -> Briefing:
    t0 = time.perf_counter()
    seeds = await cg.seeds(task)
    seed_ids = sorted(seeds.ids)
    seed_files = {split_id(i)[1] for i in seed_ids}
    dist = await cg.walk(seed_ids, traverse=traverse)
    scored: list[Item] = []
    for ch in changes:
        touched = cg.touched_entities(touched_names(ch.patch))
        sc = cg.score(touched, dist, seed_files)
        syms = sorted({cg.short(i) for ids in touched.values() for i in ids if not i.startswith("file:")})
        scored.append(Item(ch, sc, sorted(touched), syms))
    scored.sort(key=lambda it: (-it.score, it.change.key))
    keep = [it for it in scored if it.score >= min_score][:max_items]
    suppressed = [(it.change.key, f"{it.score:.2f}") for it in scored if it.score > 0 and it not in keep]
    for it in keep:
        targets = {i for ids in cg.touched_entities(touched_names(it.change.patch)).values() for i in ids
                   if not i.startswith("file:")}
        it.why = await _why(cg, seed_ids, targets)
    return Briefing(task, seed_ids, seeds.unresolved, keep, suppressed, time.perf_counter() - t0)
