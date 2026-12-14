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


def json_pool(path: str | Path) -> list[Change]:
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Change(**r) for r in rows]
