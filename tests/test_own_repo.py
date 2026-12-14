"""scripts/own_repo.py reads any git repo's history: commits since a date, plus unmerged local branches."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("own_repo", ROOT / "scripts" / "own_repo.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _git(repo: Path, *a: str) -> None:
    subprocess.run(["git", "-c", "user.name=Ana", "-c", "user.email=ana@example.invalid", *a], cwd=repo, check=True,
                   capture_output=True)


def test_history_reads_commits_and_open_branches(tmp_path: Path):
    _git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "app.py").write_text("def pay():\n    return 1\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "Add pay")
    _git(tmp_path, "checkout", "-q", "-b", "feature")
    (tmp_path / "app.py").write_text("def pay():\n    return 2\n", encoding="utf-8")
    _git(tmp_path, "commit", "-q", "-am", "Change pay")
    _git(tmp_path, "checkout", "-q", "main")
    rows = _mod().history(tmp_path, "2000-01-01")
    merged = [r for r in rows if r["state"] == "merged"]
    opened = [r for r in rows if r["state"] == "open"]
    assert [r["title"] for r in merged] == ["Add pay"]
    assert len(opened) == 1 and opened[0]["key"] == "branch feature" and opened[0]["author"] == "Ana"
    assert "-    return 1" in opened[0]["diff"] and "+    return 2" in opened[0]["diff"]
