"""The SQLite planner hint changes the plan, never the rows."""
from __future__ import annotations

import asyncio

import pytest

selfgraph = pytest.importorskip("selfgraph")

from headsup.store import _LABEL_SCAN, hint_label_scans  # noqa: E402


def _graph(tmp_path, hint: bool):
    from selfgraph import SelfGraph, SQLiteStore

    st = SQLiteStore(str(tmp_path / "g.sqlite"))
    if hint:
        hint_label_scans(st)
    return SelfGraph(st, namespace="t"), st


async def _fill_and_read(g):
    for i in range(30):
        await g.entities.create(name=f"thing {i:02d}", type="Widget" if i % 3 else "Gadget")
    out = []
    async for e in g.entities.iterate(type="Gadget"):
        out.append((e.id, e.name, e.type))
    res = await g.search("thing 03 widget", k=5)
    out.append(tuple(h.entity.id for h in res.hits if h.entity is not None))
    await g.close()
    return out


def test_hint_rewrites_only_label_scans(tmp_path):
    from selfgraph import SelfGraph, SQLiteStore

    st = SQLiteStore(str(tmp_path / "g.sqlite"))
    seen = []
    inner = st._fetch

    def spy(sql, params=()):  # below the hint: sees the SQL SQLite actually runs
        seen.append(sql)
        return inner(sql, params)

    st._fetch = spy
    hint_label_scans(st)
    rows = asyncio.run(_fill_and_read(SelfGraph(st, namespace="t")))
    assert rows
    label_scans = [q for q in seen if "FROM nodes n" in q and "WHERE n.ns = ? AND n.label = ? ORDER BY" in q]
    assert label_scans, "search should run at least one plain label scan"
    assert all("INDEXED BY nodes_label" in q for q in label_scans)
    assert not any(_LABEL_SCAN in q for q in seen)


def test_hint_keeps_rows_identical(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    plain = asyncio.run(_fill_and_read(_graph(tmp_path / "a", hint=False)[0]))
    hinted = asyncio.run(_fill_and_read(_graph(tmp_path / "b", hint=True)[0]))
    assert plain == hinted


def test_hint_is_idempotent(tmp_path):
    _, st = _graph(tmp_path, hint=True)
    first = st._fetch
    hint_label_scans(st)
    assert st._fetch is first
