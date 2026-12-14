"""Quick HydraDB health check: entity/relation counts and the SelfGraph write lock."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from headsup.store import open_graph  # noqa: E402


async def main() -> None:
    g = open_graph("hydradb")
    try:
        for q in ("MATCH (n:Entity) RETURN count(*) AS n",
                  "MATCH (n:_SgWriteLock) RETURN n.id AS id, n.fence AS fence, n.holder AS holder LIMIT 3"):
            try:
                print(q[:40], (await g.run_cypher(q)).rows)
            except Exception as exc:  # report, keep going
                print(q[:40], "ERROR", str(exc)[:300])
    finally:
        await g.close()


asyncio.run(main())
