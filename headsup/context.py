"""Cross-file context for a coding agent, on any repository: the same retriever that was scored in Layer 6
(eval/cceval_ctx.py:graph_context), not a re-implementation.

Given the file being edited and the code before the cursor, it resolves imports, receiver types, class members
and base classes through the SelfGraph code graph and returns the definitions from other files, capped at a
token budget. The repository is indexed once into its own graph namespace.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IGNORE = ["tests/", "test/", "docs/", "examples/", "benchmarks/", "node_modules/", "dist/", "build/", ".venv/", "vendor/"]
_graphs: dict[str, object] = {}


def _retriever():
    if str(ROOT / "eval") not in sys.path:
        sys.path.insert(0, str(ROOT / "eval"))
    import cceval_ctx  # noqa: PLC0415  (needs tiktoken and SelfGraph, installed by make setup)

    return cceval_ctx


async def repo_graph(repo: Path, store: str = "sqlite"):
    """Index `repo` once (SelfGraph code.index) and keep its CodeGraph in memory."""
    from .codegraph import CodeGraph
    from .store import open_graph

    key = f"{store}:{repo.resolve()}"
    if key not in _graphs:
        name = repo.resolve().name.removeprefix("own-")
        g = open_graph(store, namespace=f"own_{name}", sqlite_file=f"own_{name}.sqlite")
        await g.code.index(str(repo), ignore=IGNORE, limits={"files": 5000})
        cg = CodeGraph(g)
        await cg.load()
        _graphs[key] = cg
    return _graphs[key]


async def cross_file_context(repo: Path, file: str, code_before_cursor: str, max_tokens: int = 1500,
                             store: str = "sqlite") -> tuple[str, dict]:
    cc = _retriever()
    cg = await repo_graph(repo, store)
    task = {"prompt": code_before_cursor, "meta": {"file": file.replace("\\", "/")}}
    text, info = await cc.graph_context(cg, repo, task, max_tokens)
    return text, info
