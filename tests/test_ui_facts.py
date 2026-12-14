"""The UI prints no number of its own: every figure comes from ui/data/facts.json, and facts.json must match the
committed result files. If a result changes and the UI data is not regenerated, these tests fail."""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FACTS = json.loads((ROOT / "ui" / "data" / "facts.json").read_text(encoding="utf-8"))


def _export():
    spec = importlib.util.spec_from_file_location("export_ui_data", ROOT / "scripts" / "export_ui_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def test_layer6_matches_results():
    res = _load("eval/results/layer6_cceval.json")
    assert FACTS["l6"]["n"] == res["n_tasks"]
    assert FACTS["l6"]["arms"] == res["arms"]
    assert FACTS["l6"]["tests"] == res["tests"]
    assert FACTS["l6"]["sensitivity"] == res["sensitivity"]
    assert FACTS["l6"]["rows"] == sum(a["n"] for a in res["arms"].values())
    assert all(a["failed"] == 0 for a in res["arms"].values())


def test_layer1_bootstrap_recomputes():
    pq = _load("eval/results/layer1_sqlite_per_query.json")
    boot = _export().paired_bootstrap
    qs = sorted(pq["headsup"])
    for metric, got in FACTS["l1"]["tests"].items():
        want = boot([pq["headsup"][q][metric] for q in qs], [pq["hybrid"][q][metric] for q in qs])
        assert got == want, metric
    summary = _load("eval/results/layer1_sqlite.json")["comparisons"]["headsup_vs_hybrid"]
    assert abs(FACTS["l1"]["tests"]["recall@5"]["diff"] - summary["mean_diff"]) < 1e-12
    assert FACTS["l1"]["tests"]["recall@5"]["ci"] == [summary["ci95_low"], summary["ci95_high"]]


def test_layer2_and_live_match():
    assert FACTS["l2"] == _load("eval/layer2/summary.json")
    live = _load("docs/live/hydra-db-selfgraph.json")
    assert FACTS["live"]["pairs"] == len(live["collisions"])
    assert FACTS["live"]["hidden"] == live["hidden_collisions"]
    assert FACTS["live"]["hidden"] == sum(c["kind"] == "call edge" and not c["shared_files"] for c in live["collisions"])


def test_published_baselines_are_labeled_with_sources():
    assert all(x["source"].startswith("arXiv ") and 0 < x["gain"] < 20 for x in FACTS["published"])


def test_ui_has_no_hardcoded_results():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    script = html[html.index("<script>"):]
    markup = re.sub(r"<script>.*", "", html, flags=re.S)
    for needle in ("9.5", "39.5", "49.0", "50 wins", "of 12", "2,000", "39 passed", "5 ms", "8.7", "8.2"):
        assert needle not in markup, needle
        assert needle not in script, needle
