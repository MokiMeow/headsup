"""Parser-independent code units, skeletons and gold scopes, from Python's own `ast` (not SelfGraph).

Used the same way by every Layer 4 arm, and for gold labels, so neither the retriever's parser nor the
packaging decides what counts as correct.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass

MAX_UNIT = 120   # a longer function is split into windows
WINDOW = 80
MODULE_BLOCK = 40


@dataclass
class Unit:
    path: str
    a: int
    b: int
    qual: str          # Class.method, function, "<module>", or Class (class header)
    kind: str          # function | method | class_header | module
    part: str = ""

    def header(self) -> str:
        label = self.qual if self.kind != "module" else "module-level code"
        return f"# {self.path}:{self.a}-{self.b} {label}{self.part}"


def _start(node) -> int:
    return min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])


def _defs(tree):
    """Yield (node, qualname, parent_is_class) for every def/class, outermost first."""
    def walk(body, prefix, in_class):
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = f"{prefix}.{node.name}" if prefix else node.name
                yield node, q, in_class
                if isinstance(node, ast.ClassDef):
                    yield from walk(node.body, q, True)
                # nested functions stay inside their parent's unit and scope
    yield from walk(tree.body, "", False)


def parse(text: str):
    try:
        return ast.parse(text)
    except SyntaxError:
        return None


def units(path: str, text: str) -> list[Unit]:
    lines = text.splitlines()
    tree = parse(text)
    if tree is None:
        return [Unit(path, a + 1, min(a + MODULE_BLOCK, len(lines)), "<module>", "module")
                for a in range(0, max(len(lines), 1), MODULE_BLOCK)]
    out: list[Unit] = []
    covered = [False] * (len(lines) + 2)
    for node, q, in_class in _defs(tree):
        a, b = _start(node), node.end_lineno
        if isinstance(node, ast.ClassDef):
            first_child = min((_start(c) for c in node.body
                               if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))), default=b + 1)
            hb = min(first_child - 1, b, a + MODULE_BLOCK - 1)
            out.append(Unit(path, a, hb, q, "class_header"))
            if not in_class:
                for i in range(a, b + 1):
                    covered[i] = True
            continue
        kind = "method" if in_class else "function"
        if b - a + 1 <= MAX_UNIT:
            out.append(Unit(path, a, b, q, kind))
        else:
            for k, s in enumerate(range(a, b + 1, WINDOW)):
                out.append(Unit(path, s, min(s + WINDOW - 1, b), q, kind, f" (part {k + 1})"))
        if not in_class:
            for i in range(a, b + 1):
                covered[i] = True
    block: list[int] = []
    for i in range(1, len(lines) + 1):
        if not covered[i] and lines[i - 1].strip():
            if block and (i - block[-1] > 1 or len(block) >= MODULE_BLOCK):
                out.append(Unit(path, block[0], block[-1], "<module>", "module"))
                block = []
            block.append(i)
    if block:
        out.append(Unit(path, block[0], block[-1], "<module>", "module"))
    return sorted(out, key=lambda u: (u.a, u.b))


def render(u: Unit, lines: list[str]) -> str:
    return u.header() + "\n" + "\n".join(lines[u.a - 1:u.b])


def skeleton(path: str, text: str, cap: int = 60) -> str:
    tree = parse(text)
    lines = text.splitlines()
    rows = []
    if tree is not None:
        for node, q, _ in _defs(tree):
            depth = q.count(".")
            rows.append(f"{node.lineno}: {'    ' * depth}{lines[node.lineno - 1].strip()}")
    more = f"\n... {len(rows) - cap} more declarations" if len(rows) > cap else ""
    return f"## declarations in {path}\n" + "\n".join(rows[:cap]) + more


def scope_at(text: str, line: int) -> tuple[str, str]:
    """Innermost function/method scope containing `line`; else class body; else module. -> (qual, kind)"""
    tree = parse(text)
    if tree is None:
        return "<module>", "module"
    best_fn, best_cls = None, None
    for node, q, in_class in _defs(tree):
        a, b = _start(node), node.end_lineno
        if a <= line <= b:
            span = b - a
            if isinstance(node, ast.ClassDef):
                if best_cls is None or span < best_cls[0]:
                    best_cls = (span, q)
            elif best_fn is None or span < best_fn[0]:
                best_fn = (span, q)
    if best_fn:
        return best_fn[1], "function"
    if best_cls:
        return best_cls[1], "class_body"
    return "<module>", "module"
