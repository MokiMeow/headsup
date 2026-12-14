"""Open the SelfGraph graph on SQLite or on the local HydraDB node."""
from __future__ import annotations

from pathlib import Path

from selfgraph import SelfGraph

ROOT = Path(__file__).resolve().parents[1]


def open_graph(store: str = "hydradb", namespace: str = "django", sqlite_file: str = "headsup.sqlite") -> SelfGraph:
    if store == "sqlite":
        from selfgraph import SQLiteStore

        return SelfGraph(SQLiteStore(str(ROOT / "data" / sqlite_file)), namespace=namespace)
    from selfgraph import HydraDBStore

    token = (ROOT / ".hydradb" / "auth-token").read_text(encoding="utf-8").strip()
    return SelfGraph(HydraDBStore("bolt://127.0.0.1:7687", auth=token), namespace=namespace)
