"""Time label-less vs labelled id lookups on HydraDB, and show the plan if EXPLAIN works."""
import time
from pathlib import Path

from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parents[1]
tok = (ROOT / ".hydradb" / "auth-token").read_text(encoding="utf-8").strip()
drv = GraphDatabase.driver("bolt://127.0.0.1:7687", auth=("neo4j", tok))
with drv.session() as s:
    row = s.run("MATCH (n:Entity) RETURN n.id AS id LIMIT 1").single()
    print("sample", row["id"])
    vid = row["id"]
    for q in ("MATCH (n {id: $id}) RETURN count(*) AS c",
              "MATCH (n:Entity {id: $id}) RETURN count(*) AS c"):
        for _ in range(2):
            t = time.perf_counter()
            c = s.run(q, id=vid).single()["c"]
            print(f"{(time.perf_counter() - t) * 1000:8.1f} ms  c={c}  {q}")
        try:
            plan = s.run("EXPLAIN " + q, id=vid).consume().plan
            print("   plan:", str(plan)[:300])
        except Exception as exc:
            print("   explain failed:", str(exc)[:150])
drv.close()

