"""Claude Code UserPromptSubmit hook: brief the task before the agent starts.

Claude Code passes the hook a JSON object on stdin with the user's `prompt`. Whatever this prints to
stdout is added to the agent's context. Short prompts (under 40 characters) and slash commands are
skipped. If the graph is unavailable the hook prints nothing and exits 0, so it never blocks work.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys


async def _main(prompt: str) -> str:
    from .brief import brief
    from .changes import graph_pool, json_pool, stale_pool
    from .codegraph import CodeGraph
    from .store import open_graph

    graph = open_graph(os.environ.get("HEADSUP_STORE", "sqlite"))
    try:
        cg = CodeGraph(graph)
        await cg.load()
        await cg.load_edges()  # in-memory call paths for explanations
        path = os.environ.get("HEADSUP_CHANGES")
        pool = json_pool(path) if path else (await graph_pool(graph) or stale_pool())
        b = await brief(cg, prompt, pool, max_items=3)
        if not b.items:
            return ""
        return "<headsup-preflight>\n" + b.render(3) + "\n</headsup-preflight>"
    finally:
        await graph.close()


def main() -> int:
    try:
        prompt = str(json.load(sys.stdin).get("prompt", ""))
    except Exception:
        return 0
    if len(prompt) < 40 or prompt.lstrip().startswith("/"):
        return 0
    try:
        out = asyncio.run(_main(prompt))
    except Exception as exc:  # never block the user's prompt
        print(f"headsup hook skipped: {type(exc).__name__}", file=sys.stderr)
        return 0
    if out:
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
