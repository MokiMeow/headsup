"""Sources of other teams' changes for a briefing.

- `stale_pool`: the 205 public Django PRs from STALE-bench, used as the demo org's recent and open work.
  Team = the Django app the PR mostly touches (Django has no CODEOWNERS, so teams are simulated and
  labelled as such). Open/merged state and dates are not in the data, so the demo marks them "recent".
- `json_pool`: a JSON file of changes, for a real org (export of open PRs from GitHub).
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from .brief import Change
from .prs import load_prs


def team_of(files: list[str]) -> str:
    parts = Counter()
    for f in files:
        bits = f.split("/")
        if len(bits) > 2 and bits[0] == "django":
            key = "/".join(bits[1:3]) if bits[1] in ("contrib", "db") else bits[1]
            parts[key] += 1
    if not parts:
        return "core team (simulated)"
    return f"{parts.most_common(1)[0][0]} team (simulated)"


def stale_pool(exclude: set[int] | None = None) -> list[Change]:
    out = []
    for n, pr in load_prs().items():
        if exclude and n in exclude:
            continue
        out.append(Change(key=f"PR #{n}", title=pr.title, patch=pr.patch, team=team_of(sorted(pr.py_files)),
                          state="recent", body=pr.query[:300]))
    return out


async def graph_pool(g) -> list[Change]:
    """Changes as stored in the graph by scripts/ingest_changes.py: Change entities, TOUCHES, OWNED_BY."""
    from .codegraph import split_id

    out = []
    async for e in g.entities.iterate(type="Change"):
        res = await g.neighbors(e.id, depth=1, direction="out", types=["TOUCHES", "OWNED_BY"], limit=1000)
        targets: dict[str, set[str]] = {}
        team = "unknown team"
        # When the change happened, from SelfGraph's own event time on its TOUCHES relations.
        times = [r.event_time for r in res.relations if r.type == "TOUCHES" and r.event_time]
        when = max(times).date().isoformat() if times else ""
        for nb in res.neighbors:
            ent = nb.entity
            if ent.type == "Team":
                team = ent.name
            else:
                path = split_id(ent.id)[1]
                targets.setdefault(path, set()).add(ent.id)
        props = e.properties or {}
        out.append(Change(key=e.name, title=str(props.get("title", e.name)), patch="", team=team,
                          state=str(props.get("state", "merged")), targets=targets, entity_id=e.id,
                          when=when))
    out.sort(key=lambda c: c.key)
    return out


def json_pool(path: str | Path) -> list[Change]:
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Change(**r) for r in rows]


def since(pool: list[Change], day: str | None) -> list[Change]:
    """Only the changes dated on or after `day` (YYYY-MM-DD): "what changed while I was away"."""
    if not day:
        return pool
    return [c for c in pool if c.when and c.when[:10] >= day]
