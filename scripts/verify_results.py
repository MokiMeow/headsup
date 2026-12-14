"""Recompute every published number added after the original replay driver, from committed raw files, and fail if
any differs from the committed summary. Part of `make eval`; no network, no LLM.

Covers: Layer 1 cross-repository tables (v1 and v2 vs hybrid), the v2 selection rule, the v2 walk ablation, the UI
replication facts, briefing and startup speed summaries, and the Layer 6 HydraDB parity file (hashes are checked
against local contexts when those are present).
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "eval" / "results"
sys.path.insert(0, str(ROOT / "scripts"))
FAIL: list[str] = []
OK: list[str] = []


def read(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def check(name: str, cond: bool, detail: str = "") -> None:
    (OK if cond else FAIL).append(name + ("" if cond else f": {detail}"))


def l1_tables() -> None:
    import l1_compare  # noqa: PLC0415

    for arm, tag in (("headsup", ""), ("v2_flat", "_v2_flat_vs_hybrid")):
        committed = RES / f"layer1_all_repos{tag}.json"
        before = committed.read_text(encoding="utf-8")
        sys.argv = ["l1_compare.py", "--arm", arm]
        l1_compare.main()
        after = committed.read_text(encoding="utf-8")
        check(f"Layer 1 cross-repo table ({arm})", before == after, "recomputed table differs from the committed one")
        committed.write_text(before, encoding="utf-8")


def v2_selection() -> None:
    files = ["layer1_sqlite_v2dev.json", "layer1_pytest_sqlite_v2dev.json"]
    arms = [read(RES / f)["arms"] for f in files]
    score = {a: sum(x[a]["precision@5"] + x[a]["ndcg@10"] for x in arms) / 2 for a in ("v2_pop", "v2_flat", "v2_flatpop")}
    best = max(score, key=lambda a: (round(score[a], 6), -len(a)))
    check("v2 selection rule picks v2_flat", best == "v2_flat", f"rule picks {best}: {score}")


def boot(a, b, n=10000, seed=42):
    rng = random.Random(seed)
    d = [x - y for x, y in zip(a, b)]
    m = len(d)
    ms = sorted(sum(d[rng.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return [round(sum(d) / m * 100, 2), round(ms[int(.025 * n)] * 100, 2), round(ms[int(.975 * n) - 1] * 100, 2)]


def walk_ablation() -> None:
    committed = read(RES / "layer1_v2_walk_ablation.json")["repos"]
    names = {"django": "layer1_sqlite_abl", "pytest": "layer1_pytest_sqlite_abl", "black": "layer1_black_sqlite_abl",
             "pydantic": "layer1_pydantic_sqlite_abl", "sentry": "layer1_sentry_sqlite_heldout"}
    for repo, f in names.items():
        d = read(RES / f"{f}_per_query.json")
        qs = sorted(d["hybrid"])
        got = {k: boot([d["v2_flat"][q][k] for q in qs], [d["v2_flat_control"][q][k] for q in qs])
               for k in ("recall@5", "precision@5", "ndcg@10", "mrr")}
        check(f"v2 walk ablation ({repo})", got == committed[repo], f"{got} != {committed[repo]}")


def ui_facts() -> None:
    import export_ui_data  # noqa: PLC0415

    facts = read(ROOT / "ui" / "data" / "facts.json")
    check("UI replication facts", export_ui_data.replication_facts() == facts["replications"], "facts.json is stale")
    check("UI speed facts", export_ui_data.speed_facts() == facts["speed"], "facts.json is stale")


def speed() -> None:
    b = read(RES / "briefing_speed_sqlite.json")
    c = {x["config"]: x for x in b["configs"]}
    for name, x in c.items():
        check(f"speed: {name} keeps all briefings", x["briefings_identical_to_original"] == 205, str(x))
        check(f"speed: {name} ratio", abs(c["original"]["median_ms"] / x["median_ms"] - x["speedup_vs_original"]) < 0.06, str(x))
    st = read(RES / "startup_sqlite.json")
    check("startup: snapshot briefings identical", st["briefings_identical"] == st["tasks"] == 205, str(st))


def upstream() -> None:
    u = read(RES / "upstream_search_speed.json")
    m = u["states"]["main"]["median_ms"]
    for name, st in u["states"].items():
        check(f"upstream search: {name} identical to main", st["identical_to_main"] is True, str(st))
        check(f"upstream search: {name} ratio", abs(m / st["median_ms"] - st["speedup_vs_main"]) < 0.06, str(st))


def parity() -> None:
    p = read(RES / "layer6_hydradb_parity.json")
    rows = p["tasks"]
    check("HydraDB parity: all identical", p["identical"] == len(rows) == 50, f"{p['identical']} of {len(rows)}")
    for r in rows:
        for fld in p["compared_fields"]:
            a_, b_ = r.get(f"sha256_{fld}_sqlite"), r.get(f"sha256_{fld}_hydradb")
            check(f"parity record {r['task']} {fld}: SQLite hash equals HydraDB hash", bool(a_) and a_ == b_, f"{a_} vs {b_}")
    base = ROOT / "eval" / "layer6"
    checked = 0
    for r in rows:
        for d, side in (("ctx_test", "sqlite"), ("ctx_test_hydradb", "hydradb")):
            f = base / d / f"{r['task'].replace('/', '__')}.json"
            if f.exists():
                ctx = read(f)
                for fld in p["compared_fields"]:
                    want = r.get(f"sha256_{fld}_{side}")
                    if want:
                        checked += 1
                        check(f"parity hash {r['task']} {side} {fld}",
                              hashlib.sha256(ctx[fld].encode("utf-8")).hexdigest() == want, "hash mismatch")
    print(f"parity: {checked} context hashes checked against local files" if checked else
          "parity: contexts not present locally (make eval-fresh-l6 builds them); summary checked only")


def manifest() -> None:
    """Checks that need no third-party code: the committed hash manifest of every Layer 6 context."""
    m = read(RES / "layer6_context_manifest.json")
    for d in ("ctx_dev", "ctx_test", "ctx_test_noedges"):
        over = [t for t, r in m[d].items() if r["tokens"] > r["budget"]]
        check(f"layer6 {d}: every context within its token budget ({len(m[d])})", not over, str(over[:3]))
    check("layer6 manifest: 400 test, 400 no-edges, 100 dev, 50 HydraDB", [len(m[d]) for d in
          ("ctx_test", "ctx_test_noedges", "ctx_dev", "ctx_test_hydradb")] == [400, 400, 100, 50])
    for t, r in m["ctx_test_hydradb"].items():
        for fld in ("graph_only", "headsup"):
            check(f"manifest parity {t} {fld}: HydraDB context hash equals SQLite", r[fld] == m["ctx_test"][t][fld])
    p = read(RES / "layer6_hydradb_parity.json")
    for r in p["tasks"]:
        t = r["task"].replace("/", "__")
        check(f"parity record {t} matches manifest", r["sha256_headsup_sqlite"] == m["ctx_test"][t]["headsup"])
    local = 0
    for d, rows in m.items():
        for t, r in rows.items():
            f = ROOT / "eval" / "layer6" / d / f"{t}.json"
            if f.exists():
                c = read(f)
                local += 1
                check(f"local {d}/{t} matches manifest", all(hashlib.sha256(c[k].encode("utf-8")).hexdigest() == r[k]
                                                              for k in ("graph_only", "headsup")))
    print(f"manifest: {local} local context files checked" if local else "manifest: no local contexts; hashes checked")


def main() -> int:
    for step in (l1_tables, v2_selection, walk_ablation, ui_facts, speed, upstream, parity, manifest):
        try:
            step()
        except FileNotFoundError as e:
            FAIL.append(f"{step.__name__}: missing {e.filename}")
    print(f"verify_results: {len(OK)} checks passed, {len(FAIL)} failed")
    for f in FAIL:
        print("  FAIL", f)
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
