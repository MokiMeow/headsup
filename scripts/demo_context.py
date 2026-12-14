"""Show the cross-file context HeadsUp gives a coding agent at a real cursor position, in all three modes.

  python scripts/demo_context.py --repo vendor/l1-black --file src/black/linegen.py --line 420 [--ask]

Cuts the file at --line (the code before the cursor is lines 1..line-1), prints the context each mode builds
(vector only, graph only, HeadsUp = graph then vector), and the real next line. With --ask, it also asks the
Codex CLI to complete the line with each context and reports which completions match exactly.
Writes eval/results/demo_context_<repo>_<line>.json.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from headsup.context import cross_file_context  # noqa: E402

PROMPT = """Complete the next line of this Python file. Output only that one line of code, nothing else.

{context}
# Current file: {file}
{before}"""


def ask(prompt: str) -> str:
    r = subprocess.run(["codex.cmd" if sys.platform == "win32" else "codex", "exec", "-m", "gpt-6.1-sol",
                        "-c", "model_reasoning_effort=low", "-s", "read-only", "--skip-git-repo-check", "--ephemeral",
                        "-"], input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=300)
    lines = [ln for ln in r.stdout.strip().splitlines() if ln.strip() and not ln.startswith("```")]
    return lines[-1] if lines else ""


async def main(a) -> None:
    repo = (ROOT / a.repo).resolve()
    text = (repo / a.file).read_text(encoding="utf-8").splitlines()
    before = "\n".join(text[:a.line - 1]) + "\n"
    truth = text[a.line - 1]
    out = {"repo": a.repo, "file": a.file, "line": a.line, "truth": truth, "modes": {}}
    for mode in ("vector", "graph", "headsup"):
        t0 = time.perf_counter()
        ctx, info = await cross_file_context(repo, a.file, before, a.budget, mode=mode)
        secs = round(time.perf_counter() - t0, 2)
        row = {"seconds": secs, "tokens": info.get("tokens"), "vector_sources": info.get("vector_sources", [])[:5],
               "context": ctx}
        if a.ask:
            pred = ask(PROMPT.format(context=ctx, file=a.file, before=before[-6000:]))
            row["prediction"] = pred
            row["exact"] = pred.strip() == truth.strip()
        out["modes"][mode] = row
        print(f"\n===== {mode}: {row['tokens']} tokens, {secs}s" + (f", exact={row['exact']}" if a.ask else ""))
        print(ctx[:1800])
        if a.ask:
            print("prediction:", row["prediction"])
    print("\ntruth:", truth)
    name = Path(a.repo).name
    (ROOT / "eval" / "results" / f"demo_context_{name}_{a.line}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--file", required=True)
    ap.add_argument("--line", type=int, required=True)
    ap.add_argument("--budget", type=int, default=1500)
    ap.add_argument("--ask", action="store_true")
    asyncio.run(main(ap.parse_args()))
