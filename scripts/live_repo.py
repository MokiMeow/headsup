"""Live demo on a real repository: index its current code, load its OPEN pull requests (real authors, real
diffs, read-only through `gh`), and report which open PRs collide, directly or through the call graph.

  python scripts/live_repo.py hydra-db/selfgraph [--store sqlite|hydradb] [--limit 60]

Writes docs/live/<owner>-<repo>.md and .json. Nothing is posted anywhere.
"""
from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from headsup.brief import Change, brief  # noqa: E402
from headsup.codegraph import CodeGraph, split_id  # noqa: E402
from headsup.store import open_graph  # noqa: E402

DIFF_FILE = re.compile(r"^diff --git a/(\S+) b/(\S+)")
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)")
CODE = (".py", ".ts", ".tsx", ".js", ".rs", ".go")


def sh(*a: str, cwd: Path | None = None) -> str:
    return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout


def old_lines(diff: str) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    cur, old = None, 0
    for line in diff.splitlines():
        m = DIFF_FILE.match(line)
        if m:
            cur = m.group(1) if m.group(1).endswith(CODE) and "test" not in m.group(1).lower() else None
            if cur:
                out.setdefault(cur, [])
            continue
        h = HUNK.match(line)
        if h:
            old = int(h.group(1))
            continue
        if cur is None or line.startswith(("---", "+++")):
            continue
        if line.startswith("-"):
            out[cur].append(old)
            old += 1
        elif line.startswith("+"):
            out[cur].append(max(old - 1, 1))
        elif line.startswith(" "):
            old += 1
    return out


def touched(cg: CodeGraph, diff: str) -> dict[str, set[str]]:
    """file -> innermost declarations whose line span holds a changed line (from the graph's own spans)."""
    res: dict[str, set[str]] = {}
    for path, lines in old_lines(diff).items():
        decls = [(i, cg.span[i]) for i in cg.by_file.get(path, ()) if i in cg.span]
        hit = set()
        for ln in lines:
            inside = [(e - s, i) for i, (s, e, _) in decls if s <= ln <= e and not i.startswith("class:")]
            if inside:
                hit.add(min(inside)[1])
        res[path] = hit or ({"file:" + path} if path in cg.files else set())
    return {p: ids for p, ids in res.items() if ids}


async def main(repo: str, store: str, limit: int) -> None:
    owner, name = repo.split("/")
    wt = ROOT / "vendor" / f"live-{name}"
    if not wt.exists():
        sh("git", "clone", "--depth", "1", f"https://github.com/{repo}.git", str(wt))
    else:
        sh("git", "fetch", "--depth", "1", "origin", cwd=wt)
        sh("git", "reset", "--hard", "FETCH_HEAD", cwd=wt)
    head = sh("git", "rev-parse", "HEAD", cwd=wt).strip()
    prs = json.loads(sh("gh", "pr", "list", "-R", repo, "--state", "open", "--limit", str(limit),
                        "--json", "number,title,author,createdAt,isDraft,baseRefName"))
    g = open_graph(store, namespace=f"live_{name}", sqlite_file=f"live_{name}.sqlite")
    t0 = time.perf_counter()
    try:
        await g.code.index(str(wt), ignore=["tests/", "test/", "docs/", "examples/", "benchmarks/", "node_modules/"],
                           limits={"files": 5000})
        cg = CodeGraph(g)
        await cg.load()
        await cg.load_edges()  # in-memory call paths for explanations
        changes: list[Change] = []
        info = {}
        for pr in prs:
            try:
                diff = sh("gh", "pr", "diff", str(pr["number"]), "-R", repo)
            except subprocess.CalledProcessError:
                continue
            tg = touched(cg, diff)
            if not tg:
                continue
            who = pr["author"]["login"]
            ch = Change(key=f"PR #{pr['number']}", title=pr["title"], patch="", team=f"@{who}",
                        state="draft" if pr.get("isDraft") else "open", when=pr["createdAt"][:10], targets=tg)
            changes.append(ch)
            ents = sorted(e for ids in tg.values() for e in ids)
            info[ch.key] = {"title": pr["title"], "author": who, "created": pr["createdAt"][:10], "entities": ents}
            # store the open PR in the graph too, next to the code it edits
            rels = [{"from_entity": {"type": "Change", "name": ch.key}, "type": "TOUCHES", "to_entity": e} for e in ents]
            rels.append({"from_entity": {"type": "Change", "name": ch.key}, "type": "OWNED_BY",
                         "to_entity": {"type": "Person", "name": who}})
            await g.insert.text(f"{ch.key}: {pr['title']}\nAuthor: @{who}\nOpened: {pr['createdAt']}",
                                source_id=f"pr/{pr['number']}", replace_source=True,
                                facts={"entities": [{"type": "Change", "name": ch.key,
                                                     "properties": {"title": pr["title"], "state": ch.state}},
                                                    {"type": "Person", "name": who}],
                                       "relations": rels})
        # pairwise collisions between open PRs
        one_hop: dict[str, set[str]] = {}

        async def hop(eid: str) -> set[str]:
            if eid not in one_hop:
                try:
                    r = await g.neighbors(eid, depth=1, direction="both", types=["CALLS", "CONSTRUCTS", "EXTENDS"],
                                          limit=200)
                    one_hop[eid] = {nb.entity.id for nb in r.neighbors}
                except Exception:
                    one_hop[eid] = set()
            return one_hop[eid]

        collisions = []
        for a, b in itertools.combinations(changes, 2):
            ea = {e for ids in a.targets.values() for e in ids}
            eb = {e for ids in b.targets.values() for e in ids}
            files_a, files_b = set(a.targets), set(b.targets)
            shared = ea & eb
            same_entity = sorted(e for e in shared if not e.startswith("file:"))  # a real function or method
            # Same file: the two PRs edit the same source file, even if they edit different declarations in it.
            same_file_only = not same_entity and bool(files_a & files_b)
            linked = []
            if not same_entity:
                for x in sorted(ea):
                    if x.startswith("file:"):
                        continue
                    near = await hop(x)
                    for y in sorted(eb & near):
                        if not y.startswith("file:"):  # only declaration-to-declaration call edges count
                            linked.append((x, y))
            if same_entity or same_file_only or linked:
                collisions.append({
                    "a": a.key, "b": b.key, "a_author": a.team, "b_author": b.team,
                    "kind": "same function" if same_entity else ("call edge" if linked else "same file"),
                    "shared_files": sorted(files_a & files_b),
                    "same": [cg.short(e) for e in same_entity][:6],
                    "links": [f"{cg.short(x)} <-> {cg.short(y)}" for x, y in linked][:6],
                    "edges": sorted({tuple(sorted((x, y))) for x, y in linked}),
                })
        hidden = [c for c in collisions if c["kind"] == "call edge" and not c["shared_files"]]
        hidden_edges = sorted({tuple(e) for c in hidden for e in c["edges"]})
        out_dir = ROOT / "docs" / "live"
        out_dir.mkdir(parents=True, exist_ok=True)
        data = {"repo": repo, "head": head, "open_prs": len(prs), "prs_with_code": len(changes),
                "collisions": collisions, "hidden_collisions": len(hidden), "hidden_edges": len(hidden_edges), "seconds": round(time.perf_counter() - t0),
                "prs": info, "store": store}
        (out_dir / f"{owner}-{name}.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
        lines = [f"# HeadsUp on {repo} (live, read-only)", "",
                 f"Code at `{head[:10]}`. {len(prs)} open PRs, {len(changes)} of them edit indexed code.",
                 f"{len(collisions)} PR pairs overlap: "
                 f"{sum(c['kind'] == 'same function' for c in collisions)} edit the same function or method, "
                 f"{sum(c['kind'] == 'same file' for c in collisions)} only the same file, and "
                 f"{sum(c['kind'] == 'call edge' for c in collisions)} edit declarations joined by a direct call, construct or inherit edge. "
                 f"**{len(hidden)} call-edge pairs share no code file** ({len(hidden_edges)} distinct edges), "
                 f"so a file-overlap check would not flag them.", "",
                 "Scope: source files only (tests, docs and examples are not indexed); PR diffs are mapped onto the "
                 "current HEAD, so a PR far behind main can map imprecisely. An overlap means \"read the other PR "
                 "first\", not a proven conflict.", "",
                 "| PR | Author | PR | Author | How they collide | Where |", "|---|---|---|---|---|---|"]
        for c in sorted(collisions, key=lambda c: (c["kind"] != "call edge" or bool(c["shared_files"]), c["a"])):
            where = ", ".join(c["same"] or c["links"])
            tag = c["kind"] + ("" if c["shared_files"] else ", no shared file")
            lines.append(f"| {c['a']} | {c['a_author']} | {c['b']} | {c['b_author']} | {tag} | `{where}` |")
        (out_dir / f"{owner}-{name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines[:6]))
    finally:
        await g.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--store", default="sqlite", choices=["sqlite", "hydradb"])
    ap.add_argument("--limit", type=int, default=60)
    a = ap.parse_args()
    asyncio.run(main(a.repo, a.store, a.limit))
