"""A faster, exact drop-in for SelfGraph's retrieval._index_scores (the seed scan behind graph.search).

The original walks every indexed entity in Python for every query: a type check, a stem lookup per query term
and a substring test per query term. On the Django graph (30,791 entities) that is about 175 ms per search and 97%
of a HeadsUp briefing. This version builds, once per seed index:

  - postings: stem -> indices of the entries that hold it (replaces the per-entry stem lookups),
  - names:    folded name -> indices (replaces the per-entry exact-name test),
  - blob:     every folded text joined with NUL, plus start offsets, so a query term's substring hits come from
              str.find in C, one jump per matching entry (replaces the per-entry substring loop).

Per query it then touches only the entries that can score, and scores them with SelfGraph's own functions, so
the result is identical: same entities, same floats. scripts/check_fast_seed.py checks that on every STALE task
and on synthetic edge cases; scripts/bench_briefing.py checks every briefing end to end. This file does not modify
SelfGraph on disk; `install()` swaps the function in for this process. It is written as a candidate upstream patch.
"""
from __future__ import annotations

import math
from array import array
from bisect import bisect_right
from collections import Counter
from itertools import compress

_CACHE: dict[int, tuple[list, dict]] = {}
_GREP_CACHE_MAX = 10_000_000  # cached substring hits across all terms (4 bytes each, so at most about 40 MB)


def _build(entries: list) -> dict | None:
    from selfgraph import retrieval as R  # noqa: F401  (import kept local: optional dependency)

    folded = [e[1] for e in entries]
    if any("\x00" in f for f in folded):
        return None  # a NUL inside a document would let a match span two entries: use the original scan
    postings: dict[str, list[int]] = {}
    names: dict[str, list[int]] = {}
    starts, pos = [], 0
    type_of: dict[str, int] = {}
    type_idx: list[int] = []
    reps: list = []
    for i, (entity, f, _, counts, name) in enumerate(entries):
        ti = type_of.setdefault(entity.type, len(type_of))
        if ti == len(reps):
            reps.append(entity)
        type_idx.append(ti)
        for t in counts:
            postings.setdefault(t, []).append(i)
        names.setdefault(name, []).append(i)
        starts.append(pos)
        pos += len(f) + 1
    lengths = [e[2] for e in entries]
    type_n, type_total = [0] * len(reps), [0] * len(reps)
    for ti, ln in zip(type_idx, lengths):
        type_n[ti] += 1
        type_total[ti] += ln
    return {"postings": postings, "names": names, "blob": "\x00".join(folded), "starts": starts,
            "lengths": lengths, "type_idx": type_idx, "reps": reps, "type_n": type_n, "type_total": type_total,
            "grep_cache": {}, "grep_cached": 0, "div": [None] * len(entries)}


def _type_only(keep) -> bool:
    """True for SelfGraph search's own filter, `lambda e: key(e.type) in wanted`: it reads one attribute of the
    entity, its type, so its answer is the same for every entity of one type. Any other filter is evaluated per
    entity, as the original does."""
    code = getattr(keep, "__code__", None)
    return (code is not None and code.co_name == "<lambda>" and code.co_argcount == 1
            and code.co_filename.replace("\\", "/").endswith("selfgraph/retrieval.py")
            and code.co_names == ("type",) and set(code.co_freevars) <= {"key", "wanted"})


def _index(entries: list) -> dict | None:
    held = _CACHE.get(id(entries))
    if held is not None and held[0] is entries:
        return held[1]
    idx = _build(entries)
    _CACHE.clear()  # one live seed index per process is the common case; keeps memory bounded
    _CACHE[id(entries)] = (entries, idx)
    return idx


def _grep_hits(idx: dict, terms: list[str]) -> set[int]:
    blob, starts, out = idx["blob"], idx["starts"], set()
    n = len(starts)
    for t in terms:
        p = blob.find(t)
        while p != -1:
            i = bisect_right(starts, p) - 1
            out.add(i)
            nxt = starts[i + 1] if i + 1 < n else len(blob)
            p = blob.find(t, nxt)
    return out


def index_scores(entries, query_tokens, exact, keep, _orig=None):
    from selfgraph import retrieval as R

    idx = _index(entries)
    if idx is None:
        return _orig(entries, query_tokens, exact, keep)
    terms = R._stems(query_tokens)
    if keep is None:
        kept = None
        n, total = len(entries), sum(idx["lengths"])
    elif _type_only(keep):
        ok = [bool(keep(r)) for r in idx["reps"]]
        kept = [ok[ti] for ti in idx["type_idx"]]
        n = sum(c for c, y in zip(idx["type_n"], ok) if y)
        total = sum(c for c, y in zip(idx["type_total"], ok) if y)
    else:
        kept = [bool(keep(e[0])) for e in entries]
        n, total = sum(kept), sum(compress(idx["lengths"], kept))
    df = dict.fromkeys(terms, 0)
    cand: set[int] = set()
    for t in terms:
        post = idx["postings"].get(t, ())
        df[t] = len(post) if kept is None else sum(1 for i in post if kept[i])
        cand.update(post)
    if exact:
        for nm in exact:
            cand.update(idx["names"].get(nm, ()))
    stem_docs = set(cand)  # only these can have a non-zero BM25 part; for every other entry it is exactly 0.0
    grep_terms = [t for t in query_tokens if len(t) >= R._GREP_MIN_ASCII or not t.isascii()]
    # grep[i] == R._grep_score(query_tokens, folded_i): how many grep terms occur in entry i as a substring.
    # Each term's hit list is computed once and kept with the index, since task texts reuse the same words.
    grep = Counter()
    cache = idx["grep_cache"]
    for t in grep_terms:
        hits_t = cache.get(t)
        if hits_t is None:
            hits_t = array("i", sorted(_grep_hits(idx, [t])))
            if idx["grep_cached"] + len(hits_t) <= _GREP_CACHE_MAX:
                cache[t] = hits_t
                idx["grep_cached"] += len(hits_t)
        grep.update(hits_t)
    cand.update(grep)
    idf, avgdl = R._weights((n, total, df))
    div = idx["div"]
    gw = R._GREP_WEIGHT
    has_terms = bool(terms)
    scored = []
    for i in sorted(cand):
        if kept is not None and not kept[i]:
            continue
        entity, folded, length, counts, name = entries[i]
        if has_terms and i in stem_docs:
            tf = {t: f for t, f in counts.items() if t in terms}
            bm25 = R._bm25_counts(terms, idf, (length, tf), avgdl)
        else:
            bm25 = 0.0  # what _bm25_counts returns for an entry holding no query stem, or for no terms
        score = bm25 + gw * (grep.get(i, 0) + (bool(exact) and name in exact))
        if score > 0:
            d = div[i]
            if d is None:
                d = div[i] = R._score_log(math.e + entity.source_count)
            scored.append((entity, score / d))
    return scored


def install() -> None:
    """Swap the fast scan into the loaded SelfGraph (process-local; nothing on disk changes)."""
    from selfgraph import retrieval as R

    if getattr(R._index_scores, "_headsup_fast", False):
        return
    orig = R._index_scores

    def fast(entries, query_tokens, exact, keep):
        return index_scores(entries, query_tokens, exact, keep, _orig=orig)

    fast._headsup_fast = True
    fast._orig = orig
    R._index_scores = fast
