"""Open the SelfGraph graph on SQLite or on the local HydraDB node."""
from __future__ import annotations

from pathlib import Path

from selfgraph import SelfGraph

ROOT = Path(__file__).resolve().parents[1]

# SelfGraph's SQLite store reads every node of one label with
#   ... FROM nodes n WHERE n.ns = ? AND n.label = ? ORDER BY ...
# SQLite's planner serves that from the primary key (ns, id), because it already gives id order, and filters the
# label row by row. graph.search runs one such read per call (the 16 WriteGeneration nodes that validate the seed
# index), and on the Django graph it walks all 139,749 nodes of the namespace: about 95 ms of a 180 ms briefing.
# The (label, ns, id) index that answers it in 0.03 ms already exists; this hint makes the planner use it, as the
# store already does for its target_id and source_id indexes. Same SQL, same rows (tests/test_store_hint.py); only
# the plan changes. Prepared as a SelfGraph patch (docs/upstream/), not yet submitted.
_LABEL_SCAN = "FROM nodes n WHERE n.ns = ? AND n.label = ? ORDER BY "
_LABEL_SCAN_HINTED = "FROM nodes n INDEXED BY nodes_label WHERE n.ns = ? AND n.label = ? ORDER BY "


def hint_label_scans(store) -> None:
    """Route plain label scans in a SelfGraph SQLiteStore through the nodes_label index (process-local)."""
    fetch = store._fetch
    if getattr(fetch, "_headsup_hint", False):
        return

    def hinted(sql: str, params=()):
        if _LABEL_SCAN in sql:
            sql = sql.replace(_LABEL_SCAN, _LABEL_SCAN_HINTED, 1)
        return fetch(sql, params)

    hinted._headsup_hint = True
    store._fetch = hinted


def open_graph(store: str = "hydradb", namespace: str = "django", sqlite_file: str = "headsup.sqlite",
               planner_hint: bool = True, fast_scan: bool = True, sqlite_path: str | None = None) -> SelfGraph:
    """sqlite_path reads the same graph from another place (the hosted engine copies it to writable storage);
    the snapshot label still names sqlite_file, so the saved startup snapshot is reused."""
    if store == "sqlite":
        from selfgraph import SQLiteStore

        st = SQLiteStore(sqlite_path or str(ROOT / "data" / sqlite_file))
        if planner_hint:
            hint_label_scans(st)
        if fast_scan:
            from . import fastseed

            fastseed.install()  # exact faster seed scan for graph.search (headsup/fastseed.py); process-wide
        g = SelfGraph(st, namespace=namespace)
        g._headsup_label = f"sqlite:{sqlite_file}"  # names the snapshot cache (headsup/snapshot.py)
        return g
    from selfgraph import HydraDBStore

    token = (ROOT / ".hydradb" / "auth-token").read_text(encoding="utf-8").strip()
    g = SelfGraph(HydraDBStore("bolt://127.0.0.1:7687", auth=token), namespace=namespace)
    g._headsup_label = "hydradb:127.0.0.1:7687"
    return g
