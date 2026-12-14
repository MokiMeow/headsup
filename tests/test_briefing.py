import asyncio
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest


SEED = "function:django/a.py:parse"
OTHER = "method:django/b.py:reader.load"
FILE = "file:django/a.py"


def test_identifiers_keep_first_match_per_pattern(offline):
    text = "Use `parse()` twice: `parse`, `x`, django/utils/html.py, QuerySet, strip_tags."
    assert offline.graph.extract_identifiers(text) == [
        "parse", "django/utils/html.py", "html.py", "strip_tags", "QuerySet"
    ]


@pytest.mark.parametrize(("name", "path"), [
    ("pkg.api.Client.get", "pkg/api.py"),
    ("pkg.widgets.View", "pkg/widgets/__init__.py"),
    ("pkg.unknown", "pkg/__init__.py"),
    ("other.api", None),
])
def test_longest_module_prefix(offline, name, path):
    cg = offline.graph.CodeGraph(None)
    cg.files.update({"pkg/__init__.py", "pkg/api.py", "pkg/widgets/__init__.py"})
    assert cg._module_to_file(name) == path


@pytest.mark.parametrize(("day", "keys"), [
    (None, ["old", "missing", "today", "later"]),
    ("", ["old", "missing", "today", "later"]),
    ("2025-10-01", ["today", "later"]),
    ("2025-10-03", []),
])
def test_since_is_inclusive_and_skips_undated_only_with_cutoff(offline, day, keys):
    pool = [offline.briefing.Change(key, "", "", when=date) for key, date in [
        ("old", "2025-09-30"), ("missing", ""), ("today", "2025-10-01T23:30:00Z"),
        ("later", "2025-10-02"),
    ]]
    assert [c.key for c in offline.changes.since(pool, day)] == keys


def test_graph_pool_dates_only_from_touches_and_groups_by_file(offline):
    async def changes(**filters):
        assert filters == {"type": "Change"}
        yield SimpleNamespace(id="change:1", name="PR #1", properties={"title": "Parser"})

    def neighbor(kind, entity_id, name):
        return SimpleNamespace(entity=SimpleNamespace(type=kind, id=entity_id, name=name))

    lookup = AsyncMock(return_value=SimpleNamespace(
        neighbors=[neighbor("Team", "team:core", "Core"), neighbor("File", FILE, "a.py"),
                   neighbor("Function", SEED, "parse")],
        relations=[SimpleNamespace(type=kind, event_time=datetime(2025, 10, day))
                   for kind, day in [("TOUCHES", 3), ("TOUCHES", 1), ("OWNED_BY", 9)]],
    ))
    graph = SimpleNamespace(entities=SimpleNamespace(iterate=changes), neighbors=lookup)
    change, = asyncio.run(offline.changes.graph_pool(graph))
    assert (change.team, change.when) == ("Core", "2025-10-03")
    assert change.targets == {"django/a.py": {FILE, SEED}}
    lookup.assert_awaited_once_with("change:1", depth=1, direction="out",
                                    types=["TOUCHES", "OWNED_BY"], limit=1000)


def test_ranking_and_direct_labels(offline):
    cg = offline.graph.CodeGraph(None)
    cg.seeds = AsyncMock(return_value=offline.graph.Seeds({SEED: "name", FILE: "path", OTHER: "search"}))
    changes = [offline.briefing.Change(key, key, "", targets=targets) for key, targets in [
        ("search", {"django/b.py": {OTHER}}),
        ("file", {"django/a.py": {FILE}}),
        ("both", {"django/a.py": {FILE, SEED}}),
        ("unrelated", {"django/c.py": set()}),
    ]]
    result = asyncio.run(offline.briefing.brief(cg, "parse", changes, traverse=False, max_items=2))
    assert [(i.change.key, i.score, i.label, i.why) for i in result.items] == [
        ("both", 2.5, "edits a symbol your task names", ["your task names parse, and this change edits it"]),
        ("file", 1.5, "edits a file your task names", ["your task names django/a.py, and this change edits that file"]),
    ]
    assert result.suppressed == [("search", "1.50")]


@pytest.mark.parametrize(("target", "label", "why"), [
    (SEED, "edits code that matches your task", "parse matches your task text, and this change edits it"),
    ("function:django/a.py:save", "same file as your task's code",
     "edits django/a.py, which holds code your task maps to"),
    (OTHER, "weak link", "near your task's code in the graph, but no call path of 3 steps or fewer was found"),
])
def test_failed_path_lookup_does_not_invent_a_call(offline, target, label, why):
    cg = offline.graph.CodeGraph(SimpleNamespace(find_path=AsyncMock(side_effect=TimeoutError)))
    path = offline.graph.split_id(target)[1]
    assert asyncio.run(offline.briefing._why(cg, [SEED], {target}, set(), {"django/a.py"}, [path])) == (
        label, [why]
    )


def test_shortest_explanation_uses_display_names(offline):
    def route(*ids):
        return SimpleNamespace(found=True, steps=[SimpleNamespace(entity=SimpleNamespace(id=i)) for i in ids])

    lookup = AsyncMock(side_effect=[route("function:x.py:wrap", OTHER), route(OTHER)])
    cg = offline.graph.CodeGraph(SimpleNamespace(find_path=lookup))
    cg.names[OTHER] = "Reader.load"
    seeds = [SEED, "function:x.py:wrap"]
    result = asyncio.run(offline.briefing._why(cg, seeds, {OTHER}, set(seeds), set(), []))
    assert result == ("reached in 1 call step", ["wrap", "Reader.load"])
    lookup.assert_awaited_with(seeds[1], OTHER, max_depth=3, types=["CALLS", "CONSTRUCTS", "EXTENDS"])
