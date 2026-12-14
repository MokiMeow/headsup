"""Build the Layer 5 instance set from public GitHub data (rule frozen in eval/PREREG_SGLOC.md).

  python scripts/build_sgloc.py      # writes data/sgloc/instances.jsonl

Needs `gh` (read-only calls) and a full clone of hydra-db/selfgraph at vendor/selfgraph-src.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "hydra-db/selfgraph"
SRC = ROOT / "vendor" / "selfgraph-src"
OUT = ROOT / "data" / "sgloc"
CUTOFF = "2026-12-14T12:00:00Z"


def sh(*a: str, cwd: Path | None = None) -> str:
    return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout


def is_src(path: str) -> bool:
    return path.startswith("src/selfgraph/") and path.endswith(".py")


def main() -> None:
    if not SRC.exists():
        sh("git", "clone", "-q", f"https://github.com/{REPO}.git", str(SRC))
    else:
        sh("git", "fetch", "-q", "origin", cwd=SRC)
    prs = json.loads(sh("gh", "pr", "list", "-R", REPO, "--state", "merged", "--limit", "3000",
                        "--json", "number,mergedAt,mergeCommit,closingIssuesReferences"))
    issues = {i["number"]: i for i in json.loads(sh("gh", "issue", "list", "-R", REPO, "--state", "all", "--limit",
                                                    "5000", "--json", "number,title,body,createdAt"))}
    rows = []
    for pr in sorted(prs, key=lambda p: p["number"]):
        if not pr["mergedAt"] or pr["mergedAt"] >= CUTOFF or not pr.get("mergeCommit"):
            continue
        closes = sorted({c["number"] for c in pr.get("closingIssuesReferences") or []})
        closes = [n for n in closes if n in issues]
        if not closes:
            continue
        merge = pr["mergeCommit"]["oid"]
        try:
            base = sh("git", "rev-parse", f"{merge}^1", cwd=SRC).strip()
        except subprocess.CalledProcessError:
            continue
        files = [f for f in sh("git", "diff", "--name-only", base, merge, cwd=SRC).split() if is_src(f)]
        if not 1 <= len(files) <= 3:
            continue
        patch = sh("git", "diff", "--no-color", "--unified=3", base, merge, "--", *files, cwd=SRC)
        text = "\n\n".join(f"{issues[n]['title']}\n\n{issues[n]['body'] or ''}".strip() for n in closes)
        rows.append({"instance_id": f"selfgraph-pr{pr['number']}", "pr": pr["number"], "issues": closes,
                     "problem_statement": text, "base_commit": base, "merge_commit": merge,
                     "created_at": pr["mergedAt"], "patch": patch, "gold": sorted(files)})
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "instances.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print(f"{len(rows)} instances from {len(prs)} merged PRs")


if __name__ == "__main__":
    main()
