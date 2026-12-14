"""The snapshot is reused only while the graph is unchanged, and restores the same indexes."""
from __future__ import annotations

import asyncio

import pytest

selfgraph = pytest.importorskip("selfgraph")

from headsup import snapshot  # noqa: E402


def test_snapshot_hit_then_invalidated_by_a_write(tmp_path, monkeypatch):
    from selfgraph import SelfGraph, SQLiteStore

    monkeypatch.setattr(snapshot, "CACHE", tmp_path / "cache")

    async def go():
        g = SelfGraph(SQLiteStore(str(tmp_path / "g.sqlite")), namespace="t")
        await g.entities.create(name="slugify", type="Function", properties={"line": 1})
        await g.entities.create(name="text.py", type="File")

        async def pool(_g):
            return ["change-a"]

        cg1, p1, i1 = await snapshot.prepared(g, "test", pool)
        cg2, p2, i2 = await snapshot.prepared(g, "test", pool)
        assert (i1["cache"], i2["cache"]) == ("miss", "hit")
        assert p1 == p2 == ["change-a"]
        for f in snapshot._FIELDS:
            assert getattr(cg1, f) == getattr(cg2, f), f
        await g.entities.create(name="escape", type="Function", properties={"line": 9})
        _, _, i3 = await snapshot.prepared(g, "test", pool)
        assert i3["cache"] == "miss"  # a write changed the generation token
        _, _, i4 = await snapshot.prepared(g, "test", pool, use_cache=False)
        assert i4["cache"] == "off"
        await g.close()

    asyncio.run(go())
