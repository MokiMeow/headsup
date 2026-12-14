"""Code-graph side of HeadsUp: seeds from task text, graph walk, candidate scoring.

All graph reads go through the SelfGraph SDK (entities.iterate, search, neighbors), so the same
code runs on SQLite or HydraDB.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from selfgraph import SelfGraph

DECL_TYPES = ("Function", "Method", "Class")
WALK_TYPES = ["CALLS", "CONSTRUCTS", "EXTENDS"]
MAX_NAME_FANOUT = 8  # a bare name matching more declarations than this is too generic to seed from

BACKTICK = re.compile(r"`([^`]+)`")
DOTTED = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+\b")
SNAKE = re.compile(r"\b[a-z0-9]+(?:_[a-z0-9]+)+\b")
CAMEL = re.compile(r"\b[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+\b")
PYPATH = re.compile(r"\b[\w/]+\.py\b")


def extract_identifiers(text: str) -> list[str]:
    found: list[str] = []
    for rx in (BACKTICK, PYPATH, DOTTED, SNAKE, CAMEL):
        for m in rx.findall(text):
            tok = m.strip("`().,:; ")
            if len(tok) >= 3 and tok not in found:
                found.append(tok)
    return found


def split_id(entity_id: str) -> tuple[str, str, str]:
    kind, _, rest = entity_id.partition(":")
    path, _, qual = rest.partition(":")
    return kind, path, qual


PROSE_STOP = {
    "return", "returns", "string", "number", "values", "module", "helper", "function", "existing", "remaining",
    "letters", "digits", "lowercase", "uppercase", "spaces", "remove", "removes", "convert", "converts",
    "encode", "encoded", "decode", "decoded", "integer", "default", "should", "before", "after", "update",
    "create", "delete", "object", "objects", "method", "class", "field", "fields", "request", "response",
    "settings", "options", "context", "template", "filter", "filters", "models", "result", "results",
    "single", "version", "change", "changes", "instead", "without", "within", "include", "length",
}


@dataclass
class Seeds:
    ids: dict[str, str] = field(default_factory=dict)  # entity id -> how it was found
    unresolved: list[str] = field(default_factory=list)


class CodeGraph:
    # Repository layout. Django (default): paths start with "django/", modules map from the repository root.
    # use_layout("pytest"): paths under "src/", module "_pytest.x" maps to "src/_pytest/x.py".
    PATH_PREFIXES: tuple[str, ...] = ("django/",)
    MODULE_ROOTS: tuple[str, ...] = ("",)

    @classmethod
    def use_layout(cls, name: str) -> None:
        cls.PATH_PREFIXES, cls.MODULE_ROOTS = {"django": (("django/",), ("",)), "pytest": (("src/",), ("", "src/"))}[name]

    @classmethod
    def set_layout(cls, path_prefixes: tuple[str, ...], module_roots: tuple[str, ...]) -> None:
        cls.PATH_PREFIXES, cls.MODULE_ROOTS = tuple(path_prefixes), tuple(module_roots)

    def __init__(self, graph: SelfGraph):
        self.g = graph
        self.by_name: dict[str, set[str]] = defaultdict(set)  # last name component -> decl ids
        self.by_qual: dict[str, set[str]] = defaultdict(set)  # qualified name -> decl ids
        self.by_file: dict[str, set[str]] = defaultdict(set)  # path -> decl ids
        self.files: set[str] = set()
        self.names: dict[str, str] = {}  # entity id -> display name (SelfGraph ids are lowercase)
        self.span: dict[str, tuple[int, int, str]] = {}  # entity id -> (first line, last line, signature)
        self._walk_cache: dict[str, dict[str, int]] = {}
        self.adj: dict[str, list[str]] | None = None  # filled by load_edges()

    def short(self, entity_id: str) -> str:
        return self.names.get(entity_id) or split_id(entity_id)[2] or entity_id

    async def load(self) -> None:
        # Keys are lowercase: SelfGraph lowercases entity ids, so all name matching is case-insensitive.
        for t in DECL_TYPES:
            async for e in self.g.entities.iterate(type=t):
                _, path, qual = split_id(e.id)
                self.names[e.id] = e.name
                p = e.properties or {}
                if "line" in p:
                    self.span[e.id] = (int(p["line"]), int(p.get("end_line", p["line"])), str(p.get("signature", "")))
                self.by_qual[qual.lower()].add(e.id)
                self.by_name[qual.rsplit(".", 1)[-1].lower()].add(e.id)
                self.by_file[path].add(e.id)
        async for e in self.g.entities.iterate(type="File"):
            self.files.add(split_id(e.id)[1])

    def _module_to_file(self, dotted: str) -> str | None:
        parts = dotted.split(".")
        for cut in range(len(parts), 0, -1):
            base = "/".join(parts[:cut])
            for root in self.MODULE_ROOTS:
                for cand in (root + base + ".py", root + base + "/__init__.py"):
                    if cand in self.files:
                        return cand
        return None

    async def seeds(self, text: str, use_search: bool = True, prose_names: bool = False) -> Seeds:
        s = Seeds()
        for tok in extract_identifiers(text):
            hit = False
            if tok.endswith(".py"):
                path = tok if tok.startswith(self.PATH_PREFIXES) else None
                if path is None:  # a path written from inside the source root, e.g. "_pytest/python.py" under "src/"
                    path = next((r + tok for r in self.MODULE_ROOTS if r and (r + tok) in self.files), None)
                if path and path in self.files:
                    s.ids["file:" + path] = "path"
                    hit = True
            elif "." in tok:
                f = self._module_to_file(tok)
                last = tok.rsplit(".", 1)[-1].lower()
                if f:
                    named = [i for i in self.by_file.get(f, ()) if split_id(i)[2].rsplit(".", 1)[-1] == last]
                    for i in named or ["file:" + f]:
                        s.ids.setdefault(i, "dotted")
                    hit = True
                else:
                    low = tok.lower()
                    ids = self.by_qual.get(low) or self.by_qual.get(".".join(low.split(".")[-2:]))
                    if ids and len(ids) <= MAX_NAME_FANOUT:
                        for i in ids:
                            s.ids.setdefault(i, "qualified")
                        hit = True
            if not hit and "." not in tok:
                ids = self.by_name.get(tok.lower(), set())
                if 0 < len(ids) <= MAX_NAME_FANOUT:
                    for i in ids:
                        s.ids.setdefault(i, "name")
                    hit = True
            if not hit:
                s.unresolved.append(tok)
        # "html.py" is not missing when "django/utils/html.py" in the same text resolved
        found_files = [i[5:] for i in s.ids if i.startswith("file:")]
        s.unresolved = [t for t in s.unresolved if not any(f.endswith("/" + t) for f in found_files)]
        if prose_names:
            # Plain words that are exactly a function/class name in the code (e.g. "the slugify helper").
            for w in set(re.findall(r"\b[a-z][a-z0-9_]{5,}\b", text)) - PROSE_STOP:
                ids = self.by_name.get(w, set())
                if 0 < len(ids) <= 4:
                    for i in ids:
                        if not i.startswith("method:"):
                            s.ids.setdefault(i, "prose")
        if use_search and text.strip():
            res = await self.g.search(text[:500], types=list(DECL_TYPES) + ["File"], kinds=["entity"], k=10)
            for h in res.hits:
                if h.entity is not None:
                    s.ids.setdefault(h.entity.id, "search")
        return s

    async def load_edges(self) -> None:
        """Pull every current CALLS, CONSTRUCTS and EXTENDS relation once, as an undirected adjacency list.
        Path explanations then run in memory instead of one find_path query per (seed, target) pair."""
        if self.adj is not None:
            return
        adj: dict[str, list[str]] = defaultdict(list)
        for t in WALK_TYPES:
            async for r in self.g.relations.iterate(type=t, limit=1000):
                if not r.is_current:
                    continue
                a, b = r.from_entity.lower(), r.to_entity.lower()
                adj[a].append(b)
                adj[b].append(a)
        for k in adj:
            adj[k] = sorted(set(adj[k]))
        self.adj = adj

    def shortest_paths(self, start: str, targets: set[str], max_depth: int = 3) -> dict[str, list[str]]:
        """Breadth-first search from `start` over the in-memory edges, either direction, up to max_depth steps.
        Returns target -> [start, ..., target] for every target reached. Same edge types and depth as
        find_path(start, target, max_depth=3, types=WALK_TYPES, direction="both")."""
        prev: dict[str, str | None] = {start: None}
        frontier = [start]
        found: dict[str, list[str]] = {}
        for _ in range(max_depth):
            nxt = []
            for node in frontier:
                for nb in self.adj.get(node, ()):
                    if nb not in prev:
                        prev[nb] = node
                        nxt.append(nb)
            frontier = nxt
            if not frontier:
                break
        for t in targets:
            if t in prev and t != start:
                path, cur = [], t
                while cur is not None:
                    path.append(cur)
                    cur = prev[cur]
                found[t] = path[::-1]
        return found

    async def walk(self, seed_ids: list[str], traverse: bool) -> dict[str, int]:
        """Distance map: seeds 0, graph neighbours 1 to 2 (if traverse), same-file declarations 1."""
        dist: dict[str, int] = {}
        for sid in seed_ids:
            dist[sid] = 0
        if traverse:
            for sid in seed_ids:
                if sid.startswith("file:"):
                    continue
                if sid not in self._walk_cache:
                    res = await self.g.neighbors(sid, depth=2, direction="both", types=WALK_TYPES, limit=300)
                    self._walk_cache[sid] = {n.entity.id: n.distance for n in res.neighbors}
                for nid, d in self._walk_cache[sid].items():
                    if d < dist.get(nid, 99):
                        dist[nid] = d
        seed_files = {split_id(i)[1] for i in seed_ids}
        for path in seed_files:
            for did in self.by_file.get(path, ()):
                if 1 < dist.get(did, 99):
                    dist[did] = 1
        return dist

    def touched_entities(self, touched: dict[str, set[str]]) -> dict[str, set[str]]:
        """Map a patch's {file: names} to snapshot entity ids per file (file entity always included)."""
        out: dict[str, set[str]] = {}
        for path, names in touched.items():
            ids = {"file:" + path} if path in self.files else set()
            low = {n.lower() for n in names}
            for did in self.by_file.get(path, ()):
                if split_id(did)[2].rsplit(".", 1)[-1] in low:
                    ids.add(did)
            out[path] = ids
        return out

    @staticmethod
    def score(touched_ids: dict[str, set[str]], dist: dict[str, int], seed_files: set[str]) -> float:
        total = 0.0
        for path, ids in touched_ids.items():
            for i in ids:
                if i in dist:
                    total += 1.0 / (1 + dist[i])
            if path in seed_files:
                total += 0.5
        return total
