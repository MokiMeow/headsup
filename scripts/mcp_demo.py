"""End-to-end check of the MCP server as an agent sees it: start `python -m headsup.mcp_server` over stdio, list its
tools, and call cross_file_context at a real cursor in a real repository.

  python scripts/mcp_demo.py <repo> <file> <line>     # cursor goes right after the last "." on that line

Writes docs/own/mcp-<repo>.md. Read-only.
"""
from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


async def main(repo: Path, file: str, line: int) -> None:
    lines = (repo / file).read_text(encoding="utf-8").splitlines()
    cut = lines[line - 1]
    prefix = "\n".join(lines[: line - 1] + [cut[: cut.rfind(".") + 1]])
    env = {**os.environ, "HEADSUP_REPO": str(repo), "HEADSUP_STORE": "sqlite", "SELFGRAPH_USAGE_REPORT": "off"}
    params = StdioServerParameters(command=sys.executable, args=["-m", "headsup.mcp_server"], env=env, cwd=str(ROOT))
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        tools = [t.name for t in (await s.list_tools()).tools]
        t0 = time.perf_counter()
        res = await s.call_tool("cross_file_context", {"file": file, "code_before_cursor": prefix, "max_tokens": 800})
        first = time.perf_counter() - t0
        t0 = time.perf_counter()
        await s.call_tool("cross_file_context", {"file": file, "code_before_cursor": prefix, "max_tokens": 800})
        warm = time.perf_counter() - t0
    text = "\n".join(c.text for c in res.content if getattr(c, "text", None))
    md = [f"# MCP `cross_file_context` on {repo.name.removeprefix('own-')}", "",
          f"Tools the server exposes: {', '.join(f'`{t}`' for t in tools)}.", "",
          f"Cursor: `{file}` line {line}, right after `{cut.strip()[: cut.strip().rfind('.') + 1]}`.",
          f"First call (indexes the repo once): {first:.1f} s. Next call: {warm * 1000:.0f} ms.", "",
          "What the agent receives:", "", "```python", text.strip(), "```", ""]
    out = ROOT / "docs" / "own" / f"mcp-{repo.name.removeprefix('own-')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]).resolve(), sys.argv[2], int(sys.argv[3])))
