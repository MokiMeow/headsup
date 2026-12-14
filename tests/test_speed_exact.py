"""The speed paths return exactly what the slow paths return."""
from __future__ import annotations

import asyncio

import pytest

selfgraph = pytest.importorskip("selfgraph")

from headsup import fastseed  # noqa: E402
from headsup.codegraph import CodeGraph  # noqa: E402


def test_shortest_paths_matches_bfs_rules():
    cg = CodeGraph.__new__(CodeGraph)
    cg.adj = {"a": ["b"], "b": ["a", "c"], "c": ["b", "d"], "d": ["c", "e"], "e": ["d"], "x": []}
    got = cg.shortest_paths("a", {"b", "c", "d", "e", "x", "a"}, max_depth=3)
    assert got == {"b": ["a", "b"], "c": ["a", "b", "c"], "d": ["a", "b", "c", "d"]}  # e is 4 steps: out of range
    assert cg.shortest_paths("x", {"a"}) == {}


async def _entries(tmp_path):
    from selfgraph import SelfGraph, SQLiteStore
    from selfgraph import retrieval as R

    g = SelfGraph(SQLiteStore(str(tmp_path / "g.sqlite")), namespace="t")
    names = ["slugify text helper", "Slugify", "render html escape", "QuerySet filter", "queryset values list",
             "naïve café parser", "get", "the getter", "HTMLParser feed"]
    for i, n in enumerate(names):
        await g.entities.create(name=n, type=["Function", "Class", "File"][i % 3], properties={"doc": n + " body"})
    entries = await R._seed_index(g, "t")
    return g, entries


def test_fast_scan_equals_selfgraph_scan(tmp_path):
    from selfgraph import retrieval as R

    async def go():
        g, entries = await _entries(tmp_path)
        assert entries, "the SQLite store should build a seed index"
        orig = getattr(R._index_scores, "_orig", R._index_scores)
        wanted = {"function", "class"}
        key = str.lower
        type_keep = eval("lambda e: key(e.type) in wanted", {"key": key, "wanted": wanted})  # not SelfGraph's lambda
        queries = [({"slugify"}, set()), ({"html", "escape"}, {"html"}), ({"get"}, {"get"}), ({"café"}, set()),
                   ({"zzz"}, set()), (set(), set()), ({"queryset", "values", "the"}, set())]
        for qt, exact in queries:
            for keep in (None, type_keep, lambda e: e.name.startswith("s")):
                a = orig(entries, qt, exact, keep)
                b = fastseed.index_scores(entries, qt, exact, keep, _orig=orig)
                assert sorted((e.id, s) for e, s in a) == sorted((e.id, s) for e, s in b), (qt, exact)
        await g.close()

    asyncio.run(go())


def test_type_only_detects_only_selfgraphs_filter():
    wanted, key = {"x"}, str
    assert not fastseed._type_only(lambda e: key(e.type) in wanted)  # same shape, wrong module: evaluated per entity
    assert not fastseed._type_only(lambda e: e.name == "x")
    assert not fastseed._type_only(None)


def test_search_with_type_filter_is_identical_with_fast_scan(tmp_path):
    """Covers the per-type shortcut: graph.search builds SelfGraph's own type lambda."""
    from selfgraph import retrieval as R

    async def go():
        g, _ = await _entries(tmp_path)
        before_fn = R._index_scores
        orig = getattr(before_fn, "_orig", before_fn)
        R._index_scores = orig
        try:
            out = []
            for fast in (False, True):
                if fast:
                    fastseed.install()
                for q in ("slugify helper", "QuerySet values", "html parser feed", "café"):
                    res = await g.search(q, types=["Function", "Class"], kinds=["entity"], k=5)
                    out.append([(h.entity.id, round(h.score, 12)) for h in res.hits if h.entity is not None])
            half = len(out) // 2
            assert out[:half] == out[half:]
            assert any(out[:half])
        finally:
            R._index_scores = before_fn
            await g.close()

    asyncio.run(go())
