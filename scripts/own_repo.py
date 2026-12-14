"""Use HeadsUp on any git repository, from its history alone. No pull requests, no setup, read-only.

  python scripts/own_repo.py <path-or-owner/repo> --since 2026-11-01 --task "what you are about to change" [...]

1. Indexes the repository's current code with SelfGraph (`code.index`).
2. Turns every commit since `--since` into a Change entity through `insert.text`, with TOUCHES edges to the
   declarations its diff edits (mapped onto HEAD) and OWNED_BY its author. Local branches that are not merged
   into HEAD become "open" changes.
3. Briefs each `--task` against those changes and writes docs/own/<repo>.md and .json.

Nothing is pushed or posted anywhere.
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
sys.path.insert(0, str(ROOT / "scripts"))


IGNORE = ["tests/", "test/", "docs/", "examples/", "benchmarks/", "node_modules/", "dist/", "build/", ".venv/", "vendor/"]


def git(repo: Path, *a: str) -> str:
    return subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def resolve(spec: str) -> Path:
    p = Path(spec).expanduser()
    if p.exists():
        return p.resolve()
    owner, name = spec.split("/")
    wt = ROOT / "vendor" / f"own-{name}"
    if not wt.exists():
        subprocess.run(["git", "clone", "-q", f"https://github.com/{spec}.git", str(wt)], check=True)
    return wt


def history(repo: Path, since: str) -> list[dict]:
    """Commits since a date (no merges) plus unmerged local branches, each with its diff."""
    out = []
    log = git(repo, "log", f"--since={since}", "--no-merges", "--format=%H%x1f%an%x1f%aI%x1f%s")
    for line in log.splitlines():
        sha, author, when, subject = line.split("\x1f")
        out.append({"key": sha[:8], "title": subject, "author": author, "when": when[:10], "state": "merged",
                    "diff": git(repo, "show", "--format=", "--unified=0", sha)})
    head = git(repo, "rev-parse", "HEAD").strip()
    for ref in git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").split():
        ahead = git(repo, "rev-list", "--count", f"{head}..{ref}").strip()
        if ahead == "0":
            continue
        tip = git(repo, "log", "-1", "--format=%an%x1f%aI%x1f%s", ref).strip().split("\x1f")
        out.append({"key": f"branch {ref}", "title": tip[2], "author": tip[0], "when": tip[1][:10], "state": "open",
                    "diff": git(repo, "diff", "--unified=0", f"{head}...{ref}")})
    return out


async def main(a: argparse.Namespace) -> None:
    from headsup.brief import Change, brief  # heavy imports here so history() runs without SelfGraph installed
    from headsup.codegraph import CodeGraph
    from headsup.store import open_graph
    from live_repo import touched

    repo = resolve(a.repo)
    name = repo.name.removeprefix("own-")
    head = git(repo, "rev-parse", "HEAD").strip()
    g = open_graph(a.store, namespace=f"own_{name}", sqlite_file=f"own_{name}.sqlite")
    t0 = time.perf_counter()
    try:
        await g.code.index(str(repo), ignore=IGNORE, limits={"files": 5000})
        t_index = time.perf_counter() - t0
        cg = CodeGraph(g)
        await cg.load()
        await cg.load_edges()  # in-memory call paths for explanations
        pool: list[Change] = []
        for h in history(repo, a.since):
            tg = touched(cg, h["diff"])
            if not tg:
                continue
            ch = Change(key=h["key"], title=h["title"], patch="", team=h["author"], state=h["state"], when=h["when"],
                        targets=tg)
            pool.append(ch)
            ents = sorted(e for ids in tg.values() for e in ids)
            rels = [{"from_entity": {"type": "Change", "name": ch.key}, "type": "TOUCHES", "to_entity": e} for e in ents]
            rels.append({"from_entity": {"type": "Change", "name": ch.key}, "type": "OWNED_BY",
                         "to_entity": {"type": "Person", "name": h["author"]}})
            await g.insert.text(f"{ch.key}: {h['title']}\nAuthor: {h['author']}\nDate: {h['when']}",
                                source_id=f"commit/{ch.key}", replace_source=True,
                                facts={"entities": [{"type": "Change", "name": ch.key,
                                                     "properties": {"title": h["title"], "state": h["state"]}},
                                                    {"type": "Person", "name": h["author"]}],
                                       "relations": rels})
        briefs = []
        for task in a.task:
            b = await brief(cg, task, pool, max_items=a.max)
            briefs.append({"task": task, "seconds": round(b.seconds, 3), "seeds": len(b.seeds),
                           "unresolved": b.unresolved[:10], "suppressed": b.suppressed,
                           "items": [{"key": it.change.key, "title": it.change.title, "author": it.change.team,
                                      "state": it.change.state, "when": it.change.when, "files": it.files,
                                      "symbols": it.symbols, "why": it.why} for it in b.items]})
        authors = sorted({c.team for c in pool})
        data = {"repo": a.repo if "/" in a.repo and not Path(a.repo).exists() else name, "head": head,
                "since": a.since, "declarations": len(cg.span), "files": len(cg.files), "changes": len(pool),
                "open_branches": sum(c.state == "open" for c in pool), "authors": len(authors),
                "index_seconds": round(t_index, 1), "store": a.store, "briefs": briefs}
        out = ROOT / "docs" / "own"
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{name}.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
        lines = [f"# HeadsUp on {data['repo']} (from git history, read-only)", "",
                 f"Code at `{head[:10]}`: {data['files']} source files, {data['declarations']} declarations, indexed in "
                 f"{data['index_seconds']} s on {a.store}. {len(pool)} commits since {a.since} edit indexed code "
                 f"({data['open_branches']} from unmerged branches), by {len(authors)} author(s).", "",
                 "Commit diffs are mapped onto the current HEAD, so an old commit can map imprecisely. A listed change "
                 "means \"read this first\", not a proven conflict.", ""]
        for b in briefs:
            lines += [f"## Task: {b['task']}", "",
                      f"{len(b['items'])} change(s) reach this task. Briefed in {b['seconds']} s, no LLM.", ""]
            for it in b["items"]:
                lines.append(f"- `{it['key']}` {it['title']} ({it['author']}, {it['when']}, {it['state']}): "
                             + " -> ".join(f"`{w}`" for w in it["why"]))
            if b["unresolved"]:
                lines.append(f"\nNot in the code graph: {', '.join(b['unresolved'])}")
            lines.append("")
        (out / f"{name}.md").write_text("\n".join(lines), encoding="utf-8")
        print("\n".join(lines))
    finally:
        await g.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", help="local path, or owner/repo to clone read-only")
    ap.add_argument("--since", required=True)
    ap.add_argument("--task", action="append", required=True)
    ap.add_argument("--store", default="sqlite", choices=["sqlite", "hydradb"])
    ap.add_argument("--max", type=int, default=5)
    asyncio.run(main(ap.parse_args()))
