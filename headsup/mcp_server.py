"""HeadsUp MCP server: one read-only tool any coding agent can call before it starts a task.

Run: python -m headsup.mcp_server   (stdio)
Env: HEADSUP_STORE=hydradb|sqlite (default hydradb), HEADSUP_CHANGES=path to a changes JSON (optional)
"""
from __future__ import annotations

import os

from mcp.types import ToolAnnotations

try:  # mcp 2.x renamed FastMCP to MCPServer
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP

from .brief import brief
from .changes import graph_pool, json_pool, since as since_filter, stale_pool
from .codegraph import CodeGraph
from .store import open_graph

mcp = FastMCP("headsup")
READ_ONLY = ToolAnnotations(readOnlyHint=True)
_state: dict = {}


async def _ready() -> tuple[CodeGraph, list]:
    if "cg" not in _state:
        graph = open_graph(os.environ.get("HEADSUP_STORE", "hydradb"))
        from .snapshot import prepared

        cg, cached_pool, _ = await prepared(graph, graph._headsup_label, graph_pool)  # snapshot while unchanged
        path = os.environ.get("HEADSUP_CHANGES")
        _state["cg"] = cg
        _state["pool"] = json_pool(path) if path else (cached_pool or stale_pool())
    return _state["cg"], _state["pool"]


@mcp.tool(annotations=READ_ONLY)
async def preflight(task: str, max_items: int = 5, since: str = "") -> str:
    """Call this BEFORE starting a coding task. Returns recent or in-flight changes by other teams that
    reach the code this task touches (directly or through the call graph), with the path that explains
    each one, plus identifiers the code graph could not find. Read the listed changes before editing.
    Pass since=YYYY-MM-DD to see only what changed after that day (for example, since you were last here)."""
    cg, pool = await _ready()
    b = await brief(cg, task, since_filter(pool, since or None), max_items=max_items)
    return b.render(max_items)


@mcp.tool(annotations=READ_ONLY)
async def cross_file_context(file: str, code_before_cursor: str, max_tokens: int = 1500) -> str:
    """Call WHILE writing code that uses names from other files. Give the repo-relative path of the file you
    are editing and the code before your cursor. Returns the definitions those names resolve to in other files
    (imported functions and classes, the receiver's class members and bases) read from the code graph, then
    the most similar code windows from other files, capped at max_tokens. This is the configuration that beat
    vector RAG by 9.5 points on CrossCodeEval (graph first, up to half the budget, then vector); here the vector
    part uses a local embedding model instead of the benchmark's. The repository is HEADSUP_REPO (default: .)."""
    from pathlib import Path

    from .context import cross_file_context as ctx

    text, info = await ctx(Path(os.environ.get("HEADSUP_REPO", ".")), file, code_before_cursor, max_tokens,
                           store=os.environ.get("HEADSUP_STORE", "hydradb"))
    return text or "No definitions from other files match the code before the cursor."


if __name__ == "__main__":
    mcp.run()
