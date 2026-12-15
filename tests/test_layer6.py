"""Offline checks for the saved CrossCodeEval replay."""
import json

import pytest

from scripts import fetch_data as driver


def test_replay_rejects_changed_report(tmp_path, monkeypatch):
    # Keep the real staging and row checks, but simulate the scorer's output.
    monkeypatch.setattr(driver, "CC_HASHES", {})
    report = "results/layer6_cceval.json"

    def write_report(*args, cwd):
        dest = cwd / "eval" / report
        dest.parent.mkdir()
        dest.write_text(json.dumps(replayed), encoding="utf-8", newline="")

    monkeypatch.setattr(driver, "run", write_report)
    replayed = driver.read(driver.E / report)
    driver.run_layer6(tmp_path / "matching" / "eval")
    for section, name, field in (
        ("arms", "headsup", "em"),
        ("arms", "vector", "median_input_tokens"),
        ("tests", "headsup vs vector", "em_ci"),
        ("tests", "graph_only vs vector", "wins"),
        ("sensitivity", "repo-disjoint from dev", "losses"),
    ):
        replayed = driver.read(driver.E / report)
        replayed[section][name][field] = None
        with pytest.raises(ValueError, match=field):
            driver.run_layer6(tmp_path / field / "eval")
