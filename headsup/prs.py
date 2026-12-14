"""Load STALE-bench Django PRs, clean their text, build labels, parse patches."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STALE = ROOT / "vendor" / "STALE-bench"

TEMPLATE_HEADINGS = re.compile(
    r"^#+\s*(trac ticket number|branch description|ai assistance disclosure.*|checklist)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
CHECKBOX = re.compile(r"^\s*[-*]\s*\[[ xX]\].*$", re.MULTILINE)
URL = re.compile(r"https?://\S+")


def clean_text(text: str) -> str:
    text = text or ""
    text = HTML_COMMENT.sub(" ", text)
    text = CHECKBOX.sub(" ", text)
    text = TEMPLATE_HEADINGS.sub(" ", text)
    text = URL.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


# Source layout of the repository under study. Django (the default) keeps its package at the repository root;
# use_layout("pytest") switches to pytest's src/ layout for the Layer 1 replication (eval/PREREG_L1_PYTEST.md).
LAYOUTS = {"django": ("django/",), "pytest": ("src/_pytest/", "src/pytest/")}
CODE_PREFIXES: tuple[str, ...] = LAYOUTS["django"]
EXCLUDES: tuple[str, ...] = ()  # extra path fragments that are not source (eval/l1_repos.py); none for Django


def use_layout(name: str) -> None:
    global CODE_PREFIXES
    CODE_PREFIXES = LAYOUTS[name]


def set_layout(code_prefixes: tuple[str, ...], excludes: tuple[str, ...] = ()) -> None:
    global CODE_PREFIXES, EXCLUDES
    CODE_PREFIXES, EXCLUDES = tuple(code_prefixes), tuple(excludes)


def is_code_file(path: str) -> bool:
    return (
        path.startswith(CODE_PREFIXES)
        and path.endswith(".py")
        and "/tests/" not in path
        and not path.startswith("django/tests/")
        and not any(x in path for x in EXCLUDES)
    )


@dataclass
class PR:
    number: int
    title: str
    body: str
    code_files: list[str]
    patch: str
    query: str = ""
    doc: str = ""
    py_files: set[str] = field(default_factory=set)

    @property
    def has_body(self) -> bool:
        return bool(clean_text(self.body))


def load_prs() -> dict[int, PR]:
    pairs = [json.loads(l) for l in (STALE / "instances" / "django.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    numbers = sorted({n for p in pairs for n in p["prs"]})
    prs: dict[int, PR] = {}
    for n in numbers:
        d = STALE / "patches" / "django" / f"pr{n}"
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        patch = (d / "code.patch").read_text(encoding="utf-8", errors="replace")
        pr = PR(n, meta.get("title", ""), meta.get("body", "") or "", meta.get("code_files", []), patch)
        pr.query = clean_text(pr.title + "\n" + pr.body)
        pr.doc = pr.query + "\n" + patch
        pr.py_files = {f for f in pr.code_files if is_code_file(f)}
        prs[n] = pr
    return prs


def load_stale_pairs() -> set[frozenset[int]]:
    rows = (STALE / "instances" / "django.jsonl").read_text(encoding="utf-8").splitlines()
    return {frozenset(json.loads(l)["prs"]) for l in rows if l.strip()}


def load_jsonl_prs(path: Path) -> dict[int, PR]:
    """PRs from a JSONL file of {number, title, body, code_files, patch}, prepared exactly as load_prs prepares STALE's."""
    prs: dict[int, PR] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        pr = PR(int(d["number"]), d.get("title", ""), d.get("body", "") or "", d.get("code_files", []), d.get("patch", ""))
        pr.query = clean_text(pr.title + "\n" + pr.body)
        pr.doc = pr.query + "\n" + pr.patch
        pr.py_files = {f for f in pr.code_files if is_code_file(f)}
        prs[pr.number] = pr
    return prs


def primary_labels(prs: dict[int, PR]) -> dict[int, set[int]]:
    """Positives: PRs sharing at least one non-test django/**/*.py file."""
    out = {n: set() for n in prs}
    nums = sorted(prs)
    for i, a in enumerate(nums):
        for b in nums[i + 1:]:
            if prs[a].py_files & prs[b].py_files:
                out[a].add(b)
                out[b].add(a)
    return out


def secondary_labels(prs: dict[int, PR]) -> dict[int, set[int]]:
    out = {n: set() for n in prs}
    for pair in load_stale_pairs():
        a, b = tuple(pair)
        out[a].add(b)
        out[b].add(a)
    return out


DIFF_FILE = re.compile(r"^diff --git a/(\S+) b/(\S+)", re.MULTILINE)
HUNK = re.compile(r"^@@ [^@]* @@ ?(.*)$")
DEF = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]*)")


def touched_names(patch: str) -> dict[str, set[str]]:
    """Map each changed non-test source .py file to the def/class names its hunks touch.

    Names come from hunk header context and from changed lines that start a def or class.
    """
    out: dict[str, set[str]] = {}
    current: str | None = None
    for line in patch.splitlines():
        m = DIFF_FILE.match(line)
        if m:
            path = m.group(2)
            current = path if is_code_file(path) else None
            if current:
                out.setdefault(current, set())
            continue
        if current is None:
            continue
        h = HUNK.match(line)
        if h:
            dm = DEF.match(h.group(1))
            if dm:
                out[current].add(dm.group(1))
            continue
        if line[:1] in "+-" and not line.startswith(("+++", "---")):
            dm = DEF.match(line[1:])
            if dm:
                out[current].add(dm.group(1))
    return out
