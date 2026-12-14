"""Cross-file context for a coding agent, on any repository: the configuration that won Layer 6.

Layer 6 (CrossCodeEval) scored `headsup` = graph definitions first, up to half the token budget, then vector
chunks fill the rest (eval/cceval_ctx.py: graph_context + hybrid, GRAPH_SHARE frozen on dev). This module runs that
same pipeline on a live repository:

  - graph part: eval/cceval_ctx.py:graph_context, unchanged. It resolves imports, receiver types, class members and
    base classes through the SelfGraph code graph and returns definitions from other files.
  - vector part: the benchmark shipped its own chunks (OpenAI-embedding cosine search over sliding windows). A live
    repository has none, so this module builds them the same way, locally: 10-line windows with a 5-line stride from
    every other indexed Python file, embedded with BAAI/bge-small-en-v1.5 (fastembed, CPU, no API), ranked by cosine
    similarity to the last 10 lines before the cursor. That embedding model differs from the benchmark's, so the
    measured 9.5-point gain applies to the configuration, not to this exact vector backend.
  - packing: eval/cceval_ctx.py:hybrid, unchanged, with the same budget rule.

The repository is indexed once per process into its own graph namespace; chunk embeddings are cached in memory.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IGNORE = ["tests/", "test/", "docs/", "examples/", "benchmarks/", "node_modules/", "dist/", "build/", ".venv/", "vendor/",
          "profiling/", "fixtures/"]
WINDOW, STRIDE, QUERY_LINES, TOP_K = 10, 5, 10, 10
MAX_FILE_BYTES = 200_000  # larger .py files are almost always generated data; not worth embedding
_graphs: dict[str, object] = {}
_chunks: dict[str, tuple[list[tuple[str, str]], object]] = {}
_model = None


def _retriever():
    if str(ROOT / "eval") not in sys.path:
        sys.path.insert(0, str(ROOT / "eval"))
    import cceval_ctx  # noqa: PLC0415  (needs tiktoken and SelfGraph, installed by make setup)

    return cceval_ctx


def _embedder():
    global _model
    if _model is None:
        from fastembed import TextEmbedding  # noqa: PLC0415

        _model = TextEmbedding("BAAI/bge-small-en-v1.5")
    return _model


def _ignored(rel: str) -> bool:
    return any(rel.startswith(p) or f"/{p}" in f"/{rel}" for p in IGNORE)


def windows(text: str, window: int = WINDOW, stride: int = STRIDE) -> list[str]:
    lines = text.splitlines()
    if not lines:
        return []
    starts = range(0, max(len(lines) - window, 0) + 1, stride)
    out = ["\n".join(lines[s:s + window]) for s in starts]
    if len(lines) > window and (len(lines) - window) % stride:
        out.append("\n".join(lines[-window:]))  # keep the file's tail
    return [w for w in out if w.strip()]


def repo_chunks(repo: Path) -> tuple[list[tuple[str, str]], object]:
    """(path, chunk) for every window of every indexed Python file, and their unit-length embeddings."""
    import numpy as np  # noqa: PLC0415

    key = str(repo.resolve())
    if key not in _chunks:
        items: list[tuple[str, str]] = []
        for f in sorted(repo.rglob("*.py")):
            rel = f.relative_to(repo).as_posix()
            if _ignored(rel) or f.stat().st_size > MAX_FILE_BYTES:
                continue
            try:
                text = f.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            items += [(rel, w) for w in windows(text)]
        vecs = np.array(list(_embedder().embed([c for _, c in items], batch_size=64)), dtype="float32") if items \
            else np.zeros((0, 384), dtype="float32")
        if len(vecs):
            vecs /= np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12
        _chunks[key] = (items, vecs)
    return _chunks[key]


def vector_list(repo: Path, file: str, code_before_cursor: str, k: int = TOP_K) -> list[dict]:
    """The top-k chunks from other files by cosine similarity to the last lines before the cursor."""
    import numpy as np  # noqa: PLC0415

    items, vecs = repo_chunks(repo)
    query = "\n".join(code_before_cursor.splitlines()[-QUERY_LINES:])
    if not len(items) or not query.strip():
        return []
    q = np.array(next(iter(_embedder().embed([query]))), dtype="float32")
    q /= np.linalg.norm(q) + 1e-12
    scores = vecs @ q
    me = file.replace("\\", "/")
    out = []
    for i in np.argsort(-scores, kind="stable"):
        path, chunk = items[int(i)]
        if path == me:
            continue  # the current file is already in the prompt
        out.append({"filename": path, "retrieved_chunk": chunk, "score": float(scores[int(i)])})
        if len(out) == k:
            break
    return out


async def repo_graph(repo: Path, store: str = "sqlite"):
    """Index `repo` once (SelfGraph code.index) and keep its CodeGraph in memory."""
    from .codegraph import CodeGraph
    from .store import open_graph

    key = f"{store}:{repo.resolve()}"
    if key not in _graphs:
        name = repo.resolve().name.removeprefix("own-")
        g = open_graph(store, namespace=f"own_{name}", sqlite_file=f"own_{name}.sqlite")
        await g.code.index(str(repo), ignore=IGNORE, limits={"files": 5000})
        cg = CodeGraph(g)
        await cg.load()
        _graphs[key] = cg
    return _graphs[key]


async def cross_file_context(repo: Path, file: str, code_before_cursor: str, max_tokens: int = 1500,
                             store: str = "sqlite", mode: str = "headsup") -> tuple[str, dict]:
    """mode="headsup": graph definitions then vector chunks (the Layer 6 winner); "graph": definitions only;
    "vector": chunks only. Returns the context text and details (graph info, chunk sources, token count)."""
    cc = _retriever()
    file = file.replace("\\", "/")
    info: dict = {"mode": mode}
    graph_text = ""
    if mode in ("headsup", "graph"):
        cg = await repo_graph(repo, store)
        graph_text, info["graph"] = await cc.graph_context(cg, repo, {"prompt": code_before_cursor, "meta": {"file": file}},
                                                           max_tokens)
        if mode == "graph":
            info["tokens"] = cc.ntok(graph_text)
            return graph_text, info
    vl = vector_list(repo, file, code_before_cursor)
    info["vector_sources"] = [(c["filename"], round(c["score"], 3)) for c in vl]
    task = {"vector_list": vl}
    text = cc.hybrid(graph_text, task, max_tokens) if mode == "headsup" else cc.hybrid("", task, max_tokens)
    info["tokens"] = cc.ntok(text)
    return text, info
