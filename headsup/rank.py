"""The v2 PR ranking from Layer 1 (eval/PREREG_L1_MULTI.md), for use in briefings.

v2 = reciprocal-rank fusion (k=60) of three rankings of the candidate changes against the task text:
BM25 over the change text and patch, dense similarity (bge-small, best 300-word chunk), and the code-graph score
(task text -> SelfGraph code entities -> walk -> entities each change touches). It was chosen on Django and pytest
and then scored once on black, pydantic and Sentry. scripts/check_rank_v2.py checks that this module reproduces
the evaluated rankings.
"""
from __future__ import annotations

import re
from typing import Iterable

import numpy as np

from .codegraph import CodeGraph, split_id
from .prs import clean_text

RRF_K = 60
MODEL = "BAAI/bge-small-en-v1.5"


def tokenize(text: str) -> list[str]:
    out: list[str] = []
    for raw in re.findall(r"[A-Za-z0-9_./]+", text):
        low = raw.lower()
        out.append(low)
        parts = re.split(r"[_./]|(?<=[a-z0-9])(?=[A-Z])", raw)
        out.extend(p.lower() for p in parts if p and p.lower() != low)
    return out


def chunk_words(text: str, size: int = 300) -> list[str]:
    words = text.split()
    return [" ".join(words[i:i + size]) for i in range(0, max(len(words), 1), size)] or [""]


def rank_from_scores(cands: list, scores: dict) -> list:
    return sorted(cands, key=lambda c: (-scores.get(c, 0.0), c))


def rrf(*rankings: list) -> list:
    acc: dict = {}
    for r in rankings:
        for i, c in enumerate(r):
            acc[c] = acc.get(c, 0.0) + 1.0 / (RRF_K + i + 1)
    return sorted(acc, key=lambda c: (-acc[c], c))


def change_doc(title: str, body: str, patch: str) -> str:
    return clean_text(title + "\n" + body) + "\n" + patch


class V2Ranker:
    """Holds BM25 tokens and chunk embeddings for a pool of changes, keyed by any sortable id."""

    _model = None

    def __init__(self, docs: dict) -> None:
        from rank_bm25 import BM25Okapi  # noqa: F401  (fail early if missing)

        self.keys = sorted(docs)
        self.tok = {k: tokenize(docs[k]) for k in self.keys}
        owner, chunks = [], []
        for k in self.keys:
            for c in chunk_words(docs[k]):
                chunks.append(c)
                owner.append(k)
        C = np.array(list(self.model().passage_embed(chunks, batch_size=32)))
        self.C = C / np.linalg.norm(C, axis=1, keepdims=True)
        self.owner = owner

    @classmethod
    def model(cls):
        if cls._model is None:
            from fastembed import TextEmbedding

            cls._model = TextEmbedding(MODEL)
        return cls._model

    def query_vectors(self, texts: list[str]) -> np.ndarray:
        Q = np.array(list(self.model().query_embed(texts)))
        return Q / np.linalg.norm(Q, axis=1, keepdims=True)

    async def rank(self, cg: CodeGraph, text: str, cands: Iterable, touched: dict, qvec: np.ndarray | None = None,
                   prose_names: bool = False, exclude_owner=None) -> list:
        from rank_bm25 import BM25Okapi

        cands = list(cands)
        bm = BM25Okapi([self.tok[c] for c in cands])
        r_bm25 = rank_from_scores(cands, dict(zip(cands, bm.get_scores(tokenize(text)))))
        row = (self.query_vectors([text])[0] if qvec is None else qvec) @ self.C.T
        allowed, best = set(cands), {}
        for j, o in enumerate(self.owner):
            if o in allowed and o != exclude_owner and row[j] > best.get(o, -9):
                best[o] = float(row[j])
        r_dense = rank_from_scores(cands, best)
        seeds = await cg.seeds(text, prose_names=prose_names)
        seed_ids = sorted(seeds.ids)
        seed_files = {split_id(i)[1] for i in seed_ids}
        dist = await cg.walk(seed_ids, traverse=True)
        r_graph = rank_from_scores(cands, {c: cg.score(touched[c], dist, seed_files) for c in cands})
        return rrf(r_bm25, r_dense, r_graph)
