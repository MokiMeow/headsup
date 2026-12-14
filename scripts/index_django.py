"""Index the frozen Django snapshot into a SelfGraph store.

Usage: python scripts/index_django.py [--store sqlite|hydradb]
"""
import argparse
import asyncio
import json
import time
from pathlib import Path

from selfgraph import SelfGraph, SQLiteStore

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "vendor" / "django-snap"
DATA = ROOT / "data"


def open_graph(store: str) -> SelfGraph:
    if store == "sqlite":
        return SelfGraph(SQLiteStore(str(DATA / "headsup.sqlite")), namespace="django")
    from selfgraph import HydraDBStore  # imported lazily: needs a running graph-node

    return SelfGraph(HydraDBStore(), namespace="django")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="sqlite", choices=["sqlite", "hydradb"])
    args = ap.parse_args()
    DATA.mkdir(exist_ok=True)
    graph = open_graph(args.store)
    t0 = time.perf_counter()
    result = await graph.code.index(
        str(SNAP),
        languages=["python"],
        ignore=["tests/", "docs/", "scripts/", "js_tests/", "extras/", "setup.py"],
        limits={"files": 2000},
    )
    secs = time.perf_counter() - t0
    statuses: dict[str, int] = {}
    for f in result.files:
        statuses[f.status] = statuses.get(f.status, 0) + 1
    report = {"store": args.store, "seconds": round(secs, 1), "files": statuses}
    print(json.dumps(report, indent=2))
    (DATA / f"index_report_{args.store}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    await graph.close()


if __name__ == "__main__":
    asyncio.run(main())
