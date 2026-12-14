import pytest


@pytest.fixture
def ctx(offline):
    return offline.ctx


def test_imports_resolve_relative_aliases_and_ignore_star(ctx):
    prompt = """import pkg.core, pkg.utils as u
from ..models import (
    Reader as R,
    Writer,
)
from . import helpers
from unknown import *
"""
    assert ctx.imports(prompt, "pkg/views/page.py") == [
        ("pkg", "pkg/core", None), ("u", "pkg/utils", None),
        ("R", "pkg/models", "Reader"), ("Writer", "pkg/models", "Writer"),
        ("helpers", "pkg/views", "helpers"),
    ]


def test_variable_types_include_fields_and_latest_binding(ctx):
    prompt = """data: 'Record'
self.client = Client.open()
item = Old()
item = New()
ignored = factory()
"""
    assert ctx.var_types(prompt) == {"data": "Record", "client": "Client", "item": "New"}


@pytest.mark.parametrize(("cursor", "chain"), [
    ("return self.client.fetch().rea", ["self", "client", "fetch"]),
    ("super().", ["super"]),
    ("pkg.mod.\nreturn value", []),
    ("", []),
])
def test_receiver_at_cursor(ctx, cursor, chain):
    assert ctx.receiver(cursor) == chain


def test_bases_strip_generics_and_skip_metaclass(ctx):
    prompt = "class A(Base[T], pkg.Mixin, metaclass=Meta):\n    pass\n"
    assert ctx.enclosing_bases(prompt) == ["Base", "pkg.Mixin"]
    assert ctx.enclosing_bases(prompt + "class B:\n    self.") == []


FRAGS = [("a.py", ["class Café:", "    value = 1"]), ("b.py", ["def other():"])]
TASK = {"vector_list": [
    {"filename": "z.py", "retrieved_chunk": "first\nsecond"},
    {"filename": "a.py", "retrieved_chunk": "third"},
]}


def test_pack_checks_each_line_including_separator(ctx):
    full = ctx.pack(FRAGS, 1000)
    assert full.startswith(ctx.HEAD)
    assert full.endswith("# b.py\n# def other():\n\n")
    assert "# class Café:\n#     value = 1\n" in full
    for budget in range(ctx.ntok(ctx.HEAD), ctx.ntok(full) + 1):
        packed = ctx.pack(FRAGS, budget)
        assert ctx.ntok(packed) <= budget
        assert packed.endswith("\n\n")
        assert all(line in full.splitlines() for line in packed.splitlines())
    assert ctx.pack(FRAGS, ctx.ntok(full)) == full
    assert "def other" not in ctx.pack(FRAGS, ctx.ntok(full) - 1)


def test_hybrid_preserves_released_prefix_even_when_cut_mid_chunk(ctx):
    graph = ctx.pack(FRAGS, 1000)
    vector = "".join(ctx.vector_blocks(TASK))
    assert vector.index("first") < vector.index("second") < vector.index("third")
    for budget in range(ctx.ntok(ctx.HEAD), 2 * ctx.ntok(graph + vector)):
        result = ctx.hybrid(graph, TASK, budget)
        assert ctx.ntok(result) <= budget
        prefix = ctx.HEAD
        for line in graph[len(ctx.HEAD):].splitlines(keepends=True):
            if ctx.ntok(prefix + line) > budget // 2:
                break
            prefix += line
        assert result.startswith(prefix)
        tail = result[len(prefix):]
        assert vector.startswith(tail)
        assert not tail or tail.endswith("\n")
        if tail != vector:
            next_line = vector[len(tail):].splitlines(keepends=True)[0]
            assert ctx.ntok(result + next_line) > budget
    assert ctx.hybrid(graph, TASK, 1000) == graph + vector


@pytest.mark.parametrize("builder", ["pack", "hybrid"])
def test_budget_smaller_than_heading(ctx, builder):
    budget = ctx.ntok(ctx.HEAD) - 1
    result = ctx.pack(FRAGS, budget) if builder == "pack" else ctx.hybrid(ctx.HEAD, TASK, budget)
    assert ctx.ntok(result) <= budget


def test_proxy_counts_distinct_whole_identifiers(ctx):
    assert ctx.proxy("return self.fetch(item, item)", "fetch items") == 0.5
    assert ctx.proxy("return len(self)", "anything") is None
