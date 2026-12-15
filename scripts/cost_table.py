"""Summarize saved measurements without importing or running benchmark code."""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "eval"
MISSING = "not recorded"
HEADER = [
    "| Arm | Questions | Input tokens | Output tokens | Seconds/question | Retrieval seconds |",
    "|---|---:|---:|---:|---:|---:|",
]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def fmt(value):
    return MISSING if value is None else f"{value:.6f}".rstrip("0").rstrip(".")


def stats(samples):
    values = sorted(v for v in samples if v is not None)
    if not values:
        return MISSING
    p90 = values[math.ceil(0.9 * len(values)) - 1]
    count = f" (n={len(values)})" if len(values) != len(samples) else ""
    return f"{fmt(median(values))} / {fmt(p90)}{count}"


def row(arm, n, *cells):
    return "| " + " | ".join([arm, str(n), *cells]) + " |"


def measurement(record, retrieval):
    attempts = [record]
    if record.get("first_attempt"):
        attempts.append(record["first_attempt"])

    def total(key):
        values = [a.get(key, (a.get("usage") or {}).get(key)) for a in attempts]
        return sum(values) if None not in values else None

    return (total("input_tokens"), total("output_tokens"),
            record.get("seconds_total", total("seconds")), record.get("retrieval_seconds", retrieval))


def runs(path, gold=None):
    groups = defaultdict(list)
    for record in rows(path):
        arm = record["arm"] if "arm" in record else record["cond"]
        retrieval = None
        if gold and arm in ("vector", "headsup"):
            iid = record["instance_id"]
            label = gold / f"{iid}.json"
            if label.parent == gold and label.is_file():
                data = read(label)
                if data["instance_id"] != iid:
                    raise ValueError(f"Mismatched ID in {label}")
                retrieval = data.get("seconds", {}).get("vector" if arm == "vector" else "graph")
        groups[arm, record.get("model")].append(measurement(record, retrieval))
    for (arm, model), samples in groups.items():
        name = f"{arm} ({model})" if model else arm
        yield row(name, len(samples), *(stats(column) for column in zip(*samples)))


def ranks(path):
    records = rows(path)
    timers = [r.get("seconds") or {} for r in records]
    for arm in dict.fromkeys(a for r in records for a in r["rank"]):
        times = [t.get(arm) for t in timers]
        yield row(arm, len(records), MISSING, MISSING, MISSING, stats(times))
    yield row("graph + graph_control together", len(records), MISSING, MISSING, MISSING,
              stats([t.get("graph_query") for t in timers]))
    yield row("All arms including setup", len(records), MISSING, MISSING,
              stats([t.get("total") for t in timers]), MISSING)


def summary(data, per_query):
    for arm, metrics in data["arms"].items():
        n = data.get("n_queries", data.get("n", MISSING))
        if per_query is not None and len(per_query[arm]) != n:
            raise ValueError(f"Different summary and per-query counts for {arm}")

        def pair(key):
            p50 = metrics.get("median_" + key)
            p90 = metrics.get("p90_" + key)
            if key == "retrieval_seconds" and "p50_ms" in metrics:
                # run_layer1.record uses literal zeros for untimed combinations.
                if arm.startswith("v2_") and metrics["p50_ms"] == 0:
                    return "fusion of timed arms, not timed"
                if arm not in ("hybrid", "headsup", "headsup_control", "oracle"):
                    p50 = metrics["p50_ms"] / 1000
            return MISSING if p50 is None and p90 is None else f"{fmt(p50)} / {fmt(p90)}"

        yield row(arm, n, *(pair(k) for k in ("input_tokens", "output_tokens", "seconds", "retrieval_seconds")))


def report():
    lines = [
        "# Cost and latency from saved runs", "",
        "Each cell shows **median / p90**. The p90 is the observation at rank ceil(0.90 x n), "
        "counting from one. A smaller n in a cell counts only questions with that measurement. "
        "Recorded zeros can reflect rounding.", "",
        "Question counts describe this snapshot, including partial runs. Input tokens include cached "
        "tokens. Retry totals include both attempts when recorded. Seconds per question use the saved "
        "run timer. Retrieval is shown separately. The logs contain no dollar charges.", "",
    ]

    def section(title, path, table, level="###"):
        lines.extend([f"{level} {title}", "", f"Source `{path.relative_to(ROOT).as_posix()}`", "",
                      *HEADER, *table, ""])

    results = {p.stem: read(p) for p in sorted((E / "results").glob("*.json"))}
    lines.extend(["## Layer 1", "", "The summaries give retrieval p50 in milliseconds, converted here "
                  "to seconds. The per-query files contain scores only. A p95 cannot supply a p90. "
                  "Hybrid, HeadsUp, its control and the oracle use untimed placeholders.", ""])
    for name, data in results.items():
        if name.startswith("layer1_") and "arms" in data:
            section(name.removeprefix("layer1_"), E / "results" / f"{name}.json",
                    summary(data, results.get(name + "_per_query")))

    pilot = E / "layer2/runs.jsonl"
    if pilot.exists():
        lines.extend(["## Layer 2, STALE", "", "For 12 questions the median averages the sixth and seventh "
                      "times. The pilot summary uses the seventh time alone.", ""])
        section("Saved patch runs", pilot, runs(pilot))

    lines.extend(["## Layer 3", "", "The rank logs time both graph arms together. Total time includes "
                  "indexing and graph loading. No separate timer was saved for combined rankings.", ""])
    for path in sorted((E / "results").glob("swebench_*_per_instance.jsonl")):
        section("Dev" if "_dev_" in path.stem else "Lite", path, ranks(path))

    lines.extend(["## Layers 4 and 5", "", "Retrieval uses matching issue IDs in "
                  "`eval/layer4/gold_<split>_sqlite/*.json` when present. Vector measures ranking and "
                  "packing. HeadsUp measures graph context construction after ranking and anchor selection. "
                  "These timers cover different stages and exclude indexing. Both models reuse the same contexts. "
                  "Dev records the last graph share tried.", ""])
    logs = sorted((E / "layer4").glob("runs_*_sqlite*.jsonl"))
    for path in logs:
        split, suffix = path.stem.removeprefix("runs_").split("_sqlite", 1)
        layer = 5 if split == "sgloc" else 4
        label = f"Layer {layer}, {split}" + (f" ({suffix.lstrip('_')})" if suffix else "")
        section(label, path, runs(path, E / "layer4" / f"gold_{split}_sqlite"))

    cceval = E / "layer6/runs_test.jsonl"
    if cceval.exists():
        section("Layer 6, CrossCodeEval", cceval, runs(cceval), level="##")
        results.pop("layer6_cceval", None)

    # A generated summary must never count as a second copy of a raw run.
    for name, data in results.items():
        if name.startswith("layer1_") or "arms" not in data:
            continue
        if any(name == p.stem.replace("runs_", "layer4_", 1) for p in logs):
            continue
        if (E / "results" / f"{name}_per_instance.jsonl").exists():
            continue
        section(name, E / "results" / f"{name}.json", summary(data, None), level="##")
    lines.append("Refresh this snapshot with `python scripts/cost_table.py`.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    output = ROOT / "docs/cost.md"
    output.write_text(report(), encoding="utf-8", newline="")
    print("Wrote docs/cost.md")
