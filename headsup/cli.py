"""HeadsUp command line.

  python -m headsup.cli brief "task text" [--store hydradb|sqlite] [--since YYYY-MM-DD] [--changes file.json] [--json]
  python -m headsup.cli impact django/utils/text.py:slugify [--store ...]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys

from .brief import brief
from .changes import graph_pool, json_pool, since, stale_pool
from .codegraph import CodeGraph
from .snapshot import prepared
from .store import open_graph


async def _brief(args: argparse.Namespace) -> int:
    graph = open_graph(args.store)
    try:
        cg, cached_pool, _ = await prepared(graph, graph._headsup_label, graph_pool)  # snapshot while unchanged
        pool = json_pool(args.changes) if args.changes else (cached_pool or stale_pool())
        pool = since(pool, args.since)
        b = await brief(cg, args.task, pool, max_items=args.max, ranking=args.ranking)
        if args.json:
            print(json.dumps({
                "task": b.task, "seconds": round(b.seconds, 2), "seeds": b.seeds[:20], "unresolved": b.unresolved,
                "items": [{"key": it.change.key, "title": it.change.title, "team": it.change.team,
                           "state": it.change.state, "when": it.change.when, "score": round(it.score, 2), "files": it.files,
                           "symbols": it.symbols, "why": it.why} for it in b.items],
                "suppressed": b.suppressed,
            }, indent=2))
        else:
            print(b.render(args.max))
            print(f"({b.seconds:.2f}s, store={args.store})")
    finally:
        await graph.close()
    return 0


async def _impact(args: argparse.Namespace) -> int:
    graph = open_graph(args.store)
    try:
        path, _, name = args.symbol.partition(":")
        cg = CodeGraph(graph)
        await cg.load()
        await cg.load_edges()  # in-memory call paths for explanations
        ids = [i for i in cg.by_file.get(path, ()) if i.rsplit(":", 1)[-1].rsplit(".", 1)[-1] == name]
        for i in ids:
            res = await graph.code.impact(i, direction="in", max_depth=args.depth)
            print(f"{i}: {len(res.reached)} callers within {args.depth} hops")
            for h in res.reached[:15]:
                print(f"  {h.distance}  {h.entity.id}")
    finally:
        await graph.close()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="headsup")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("brief")
    b.add_argument("task")
    b.add_argument("--store", default="hydradb", choices=["hydradb", "sqlite"])
    b.add_argument("--changes")
    b.add_argument("--max", type=int, default=5)
    b.add_argument("--since", help="only changes on or after this date, e.g. the day you went on leave")
    b.add_argument("--json", action="store_true")
    b.add_argument("--ranking", default="graph", choices=["graph", "v2"],
                   help="v2: BM25 + dense + graph fusion, the ranking that won on held-out repos (slower first call)")
    i = sub.add_parser("impact")
    i.add_argument("symbol", help="path:name, e.g. django/utils/text.py:slugify")
    i.add_argument("--store", default="hydradb", choices=["hydradb", "sqlite"])
    i.add_argument("--depth", type=int, default=2)
    a = ap.parse_args()
    return asyncio.run(_brief(a) if a.cmd == "brief" else _impact(a))


if __name__ == "__main__":
    sys.exit(main())
