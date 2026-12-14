"""Write every STALE-bench PR into the SelfGraph graph as a Change, next to the code it edits.

For each PR: the title, cleaned description and file list are stored as a source (so retrieval cites
them), plus facts with no LLM involved:
  Change --TOUCHES--> each function/method/class/file the patch edits (ids from the code index)
  Change --OWNED_BY--> Team (the Django app it mostly touches; simulated, Django has no CODEOWNERS)
The event time is the PR's base-commit date from git (approximate: when the branch started).

  python scripts/ingest_changes.py --store hydradb|sqlite
"""
from __future__ import annotations

import argparse
import asyncio
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from headsup.changes import team_of  # noqa: E402
from headsup.codegraph import CodeGraph  # noqa: E402
from headsup.prs import load_prs, touched_names  # noqa: E402
from headsup.store import open_graph  # noqa: E402

DJANGO = ROOT / "vendor" / "django"


def commit_dates(shas: set[str]) -> dict[str, str]:
    out = {}
    for sha in shas:
        r = subprocess.run(["git", "show", "-s", "--format=%cI", sha], cwd=DJANGO, capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            out[sha] = r.stdout.strip()
    return out


async def main(store: str) -> None:
    import json

    prs = load_prs()
    bases = {}
    for n in prs:
        meta = json.loads((ROOT / "vendor" / "STALE-bench" / "patches" / "django" / f"pr{n}" / "meta.json")
                          .read_text(encoding="utf-8"))
        bases[n] = meta.get("base", "")
    dates = commit_dates({b for b in bases.values() if b})
    g = open_graph(store)
    t0 = time.perf_counter()
    try:
        cg = CodeGraph(g)
        await cg.load()
        n_rel = 0
        for i, (n, pr) in enumerate(sorted(prs.items()), 1):
            touched = cg.touched_entities(touched_names(pr.patch))
            targets = sorted({e for ids in touched.values() for e in ids})
            team = team_of(sorted(pr.py_files))
            change = {"type": "Change", "name": f"PR #{n}",
                      "properties": {"title": pr.title, "pr": n, "files": sorted(pr.py_files), "state": "merged"}}
            rels = [{"from_entity": {"type": "Change", "name": f"PR #{n}"}, "type": "TOUCHES", "to_entity": t}
                    for t in targets]
            rels.append({"from_entity": {"type": "Change", "name": f"PR #{n}"}, "type": "OWNED_BY",
                         "to_entity": {"type": "Team", "name": team}})
            text = f"PR #{n}: {pr.title}\n\n{pr.query[:3000]}\n\nFiles: {', '.join(sorted(pr.py_files))}"
            when = dates.get(bases[n])
            await g.insert.text(text, source_id=f"pr/{n}", replace_source=True, event_time=when,
                                facts={"entities": [change, {"type": "Team", "name": team}], "relations": rels})
            n_rel += len(rels)
            if i % 25 == 0:
                print(f"{i}/{len(prs)} changes, {n_rel} relations, {time.perf_counter() - t0:.0f}s", flush=True)
        print(f"done: {len(prs)} changes, {n_rel} relations, {time.perf_counter() - t0:.0f}s on {store}")
    finally:
        await g.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="sqlite", choices=["sqlite", "hydradb"])
    asyncio.run(main(ap.parse_args().store))
