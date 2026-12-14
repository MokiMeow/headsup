"""Pinned input fetcher and shared target driver for Make and Windows PowerShell."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V = ROOT / "vendor"
E = ROOT / "eval"
DATA = ROOT / "data"
PINS = json.loads((E / "manifest.json").read_text(encoding="utf-8"))
REPOS = {
    "stale_bench": ("illinoisdata/STALE-bench", "STALE-bench"),
    "selfgraph": ("hydra-db/selfgraph", "selfgraph"),
    "hydradb": ("hydra-db/hydradb", "hydradb"),
}
L1 = ("sqlite", "sqlite_v2fix", "hydradb_v2fix")
CONDITIONS = ("blind", "vector", "headsup")
MODELS = {
    "": ("gpt-6.1-sol", "low", ("vector", "headsup", "no_edges", "issue_only")),
    "_astra": ("gpt-6.3-astra", "high", ("vector", "headsup")),
}
LIVE = ROOT / "docs/live/hydra-db-selfgraph.json"
GOLD = E / "layer4/gold_lite_sqlite"
RESTORED_GOLD = DATA / "gold_lite_sqlite"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run(*args, cwd=ROOT, **kwargs):
    print("+", subprocess.list2cmdline(args), flush=True)
    subprocess.run(args, cwd=cwd, check=True, **kwargs)


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], cwd=cwd, encoding="utf-8").strip()


def parquet(key):
    spec = PINS[key]
    dest = DATA / key / spec["file"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    if key == "swebench_full":
        extras = set((DATA / key).rglob("test-*.parquet")) - {dest}
        if extras:
            raise ValueError(f"Unpinned full test shards would also be read: {extras}")
    if not dest.exists():
        url = f"https://huggingface.co/datasets/{spec['dataset']}/resolve/{spec['revision']}/{spec['file']}"
        print("Downloading", url, flush=True)
        tmp = tempfile.NamedTemporaryFile(dir=dest.parent, delete=False)
        part = Path(tmp.name)
        try:
            with tmp, urllib.request.urlopen(url, timeout=120) as response:
                shutil.copyfileobj(response, tmp)
            if hashlib.sha256(part.read_bytes()).hexdigest() != spec["sha256"]:
                raise ValueError(f"SHA-256 mismatch downloading {url}")
            part.replace(dest)
        finally:
            part.unlink(missing_ok=True)
    elif hashlib.sha256(dest.read_bytes()).hexdigest() != spec["sha256"]:
        raise ValueError(f"SHA-256 mismatch in {dest}. Move it aside and rerun data.")
    print("Verified", dest.relative_to(ROOT), spec["revision"])


def fetch():
    V.mkdir(exist_ok=True)
    django = V / "django"
    if not django.exists():
        run("git", "clone", "--filter=blob:none", "https://github.com/django/django.git", django)
    if not (django / ".git").exists():
        raise ValueError(f"Expected a Git checkout at {django}")
    for key, (repo, name) in REPOS.items():
        path = V / name
        if not path.exists():
            run("git", "clone", "--filter=blob:none", "--no-checkout", f"https://github.com/{repo}.git", path)
            run("git", "checkout", "--detach", PINS[key], cwd=path)
        elif not (path / ".git").exists():
            raise ValueError(f"Expected a Git checkout at {path}")
        elif git("rev-parse", "HEAD", cwd=path) != PINS[key]:
            run("git", "checkout", "--detach", PINS[key], cwd=path)
        if git("diff", "--name-only", "HEAD", cwd=path):
            raise ValueError(f"Tracked edits in {path} would change the pinned input")
        print(name, git("rev-parse", "HEAD", cwd=path))
    snap = V / "django-snap"
    pin = PINS["django_snapshot"]
    if not snap.exists():
        run("git", "worktree", "add", "--detach", snap, pin, cwd=django)
    if not (snap / ".git").exists() or git("rev-parse", "HEAD", cwd=snap) != pin:
        raise ValueError(f"Expected {snap} at {pin}. Check the existing worktree.")
    if git("diff", "--name-only", "HEAD", cwd=snap):
        raise ValueError(f"Tracked edits in {snap} would change the pinned input")
    print("django-snap", pin)
    for key in ("swebench", "swebench_full"):
        parquet(key)


def check_roster(ids):
    digest = hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()
    if digest != PINS["swebench"]["django_ids_sha256"]:
        raise ValueError(f"{len(ids)} entries, {len(set(ids))} distinct IDs, expected the 114 pinned Lite Django IDs")


def check_pairs(records, field, arm, arms, ids):
    actual = Counter((r[field], r[arm]) for r in records)
    expected = {(i, a) for i in ids for a in arms}
    duplicates = len(records) - len(actual)
    if set(actual) != expected or duplicates:
        raise ValueError(f"{len(records)}/{len(expected)} rows, {len(expected - actual.keys())} missing, "
                         f"{duplicates} duplicates, {len(actual.keys() - expected)} unexpected")


def check_layer2(folder):
    instances = read(folder / "instances.json")
    ids = {i["id"] for i in instances}
    if len(instances) != 12 or len(ids) != 12 or set(read(folder / "briefings.json")) != ids:
        raise ValueError("Expected 12 distinct tasks with matching briefings")
    records = rows(folder / "runs.jsonl")
    check_pairs(records, "id", "cond", CONDITIONS, ids)
    if any("b_patch" not in r for r in records):
        raise ValueError("Missing saved patch")


def check_layer3(path):
    records = rows(path)
    check_roster([r["instance_id"] for r in records])
    arms = {"bm25", "dense", "hybrid", "graph", "graph_control", "headsup", "headsup_control"}
    if any(set(r["rank"]) != arms for r in records):
        raise ValueError("Expected ranks for all seven retrieval arms")


def check_layer4(path, suffix):
    model, effort, arms = MODELS[suffix]
    records = rows(path)
    ids = {r["instance_id"] for r in records}
    if len(records) != 114 * len(arms):
        raise ValueError(f"{len(records)}/{114 * len(arms)} rows, {len(ids)}/114 distinct IDs")
    check_pairs(records, "instance_id", "arm", arms, ids)
    if any((r["model"], r["effort"]) != (model, effort) or not r["status"] for r in records):
        raise ValueError(f"Expected {model} at {effort} effort and a status for each row")
    check_roster(ids)


def check_gold(folder):
    gold = [read(p) for p in folder.glob("*.json")]
    check_roster([g["instance_id"] for g in gold])
    eligible = sum(any(s["kind"] == "function" for scopes in g["gold_scopes"].values() for s in scopes)
                   for g in gold)
    if eligible != 102 or not all(g["gold_files"] for g in gold):
        raise ValueError(f"Expected complete gold and 102 eligible instances, got {eligible} eligible")


def frozen_share():
    share = read(E / "layer4/share.json")
    if (share["split"], share["n"], share["chosen"]) != ("dev", 20, 0.67):
        raise ValueError("Expected share 0.67 from the preregistered 20 completed dev instances")
    return share


def check_layer1(tag):
    base = E / "results" / f"layer1_{tag}"
    summary = read(base.with_suffix(".json"))
    raw = read(base.with_name(base.name + "_per_query.json"))
    ids = set(raw["headsup"])
    if (summary["n_queries"] != 205 or len(ids) != 205 or len(raw) != 10
            or set(raw) != set(summary["arms"]) or any(set(r) != ids for r in raw.values())):
        raise ValueError("Expected matching scores for 205 queries across 10 arms")


def before(protocol, result):
    def first(path):
        commits = git("log", "--reverse", "--format=%H", "--", f"eval/{path}").splitlines()
        if not commits:
            raise ValueError(f"No commit for eval/{path}")
        return commits[0]

    a, b = first(protocol), first(result)
    if a == b or subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=ROOT).returncode:
        raise ValueError(f"{a[:8]} does not strictly precede {b[:8]}")
    return f"{a[:8]} before {b[:8]}"


def verify():
    failures = 0

    def check(label, fn, *args):
        nonlocal failures
        try:
            detail = fn(*args)
        except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
            failures += 1
            print("FAIL", label, "-", exc)
        else:
            print("PASS", label, detail or "")

    def exists(path):
        if not path.is_file() or not path.stat().st_size:
            raise ValueError("absent or empty")

    for tag in L1:
        check(f"Layer 1 {tag} summary and 205 per-query scores", check_layer1, tag)
    for name in ("layer2/instances.json", "layer2/briefings.json", "layer2/runs.jsonl",
                 "layer2/runs_v0.jsonl", "layer2/summary.json",
                 "results/swebench_sqlite_per_instance.jsonl"):
        check(name, exists, E / name)
    check("saved SelfGraph snapshot", exists, LIVE)
    def pilot_artifacts():
        for task in read(E / "layer2/instances.json"):
            exists(E / "layer2" / f"A_{task['name']}.patch")
        if len(rows(E / "layer2/runs_v0.jsonl")) != 2:
            raise ValueError("Expected two excluded prompt trials")

    check("Layer 2 change A patches and excluded trials", pilot_artifacts)
    check("Layer 2 (12 x 3 = 36)", check_layer2, E / "layer2")
    check("Layer 3 (114 Lite)", check_layer3, E / "results/swebench_sqlite_per_instance.jsonl")
    check("Layer 4 share.json", frozen_share)
    check("Layer 4 gold (114 Lite, 102 eligible)", check_gold, GOLD if GOLD.exists() else RESTORED_GOLD)
    protocols = {
        "results/layer1_sqlite.json": "PREREG.md",
        "layer2/runs.jsonl": "PREREG_LAYER2.md",
        "results/swebench_sqlite_per_instance.jsonl": "PREREG_SWEBENCH.md",
    }
    for suffix, (model, _, arms) in MODELS.items():
        result = f"layer4/runs_lite_sqlite{suffix}.jsonl"
        check(f"{result} (114 x {len(arms)} = {114 * len(arms)}, {model})", check_layer4, E / result, suffix)
        protocols[result] = "PREREG_LAYER4.md"
    for result, protocol in protocols.items():
        check(f"{protocol} before {result}", before, protocol, result)
    return int(bool(failures))


def layer1_report():
    from run_layer1 import paired_bootstrap

    scores = {}
    for tag in L1:
        report = read(E / "results" / f"layer1_{tag}.json")
        scores[tag] = read(E / "results" / f"layer1_{tag}_per_query.json")
        print(f"\nLayer 1 {tag} (n={report['n_queries']})")
        print("arm                  R@5    P@5    MRR nDCG@10 STALE R@5   p50 ms")
        for arm, a in report["arms"].items():
            print(f"{arm:18} {a['recall@5']:6.3f} {a['precision@5']:6.3f} {a['mrr']:6.3f} "
                  f"{a['ndcg@10']:7.3f} {a['stale_recall@5']:9.3f} {a['p50_ms']:8.1f}")
        print(report["seeds"], report["notes"])
        comparisons = dict(report["comparisons"])
        if tag == "sqlite":
            raw = scores[tag]
            for metric in ("precision@5", "ndcg@10", "mrr", "stale_recall@5"):
                comparisons["headsup_vs_hybrid " + metric] = paired_bootstrap(
                    *[[raw[a][i][metric] for i in raw["headsup"]] for a in ("headsup", "hybrid")])
        for name, c in comparisons.items():
            print(name if " " in name else name + " recall@5",
                  f"{c['mean_diff']:+.4f} (95% CI {c['ci95_low']:+.4f} to {c['ci95_high']:+.4f}) "
                  f"W/T/L {c['wins']}/{c['ties']}/{c['losses']}")
    a, b = (scores[t]["headsup"] for t in L1[1:])
    print("Fixed HeadsUp scores differing across stores:", sum(a[i] != b[i] for i in a), "/", len(a))
    pilot = rows(E / "layer2/runs_v0.jsonl")
    print("Excluded Layer 2 pilot prompt:", sum(not r["merged_pass"] for r in pilot), "merged failures of", len(pilot))
    live = read(LIVE)
    print("Saved SelfGraph", live["head"][:10], "open PRs", live["open_prs"], "indexed", live["prs_with_code"],
          "authors", len({r["author"] for r in live["prs"].values()}), "pairs", len(live["collisions"]),
          dict(Counter(r["kind"] for r in live["collisions"])), "no shared file", live["hidden_collisions"],
          "distinct edges", live["hidden_edges"])


def restore_gold(dest):
    # Gold is gitignored. Reuse the grader's AST logic on just the changed files.
    from build_contexts import gold_scopes
    from run_swebench import instances

    print("Restoring missing Lite labels from base commits (no retrieval or inference).", flush=True)
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        for item in instances("lite"):
            iid = item["instance_id"]
            target = dest / f"{iid}.json"
            if target.exists():
                continue
            tree = Path(tmp) / iid
            for path in item["gold"]:
                source = (tree / path).resolve()
                if not source.is_relative_to(tree):
                    raise ValueError(f"Invalid gold path {path}")
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(subprocess.check_output(
                    ["git", "show", f"{item['base_commit']}:{path}"], cwd=V / "django"))
            record = {"instance_id": iid, "gold_files": item["gold"],
                      "gold_scopes": gold_scopes(tree, item["patch"])}
            target.write_text(json.dumps(record), encoding="utf-8", newline="")


def summary(out, store, fresh, missing):
    print("\nSummary")
    print(f"{'Layer':22} {'metric':18} {'n':>4}   scores")
    for tag in ([store] if fresh else L1):
        source = out if fresh else E
        data = read(source / "results" / f"layer1_{tag}.json")
        print(f"{'1 ' + tag:22} {'recall@5':18} {data['n_queries']:4}   " +
              "  ".join(f"{a} {data['arms'][a]['recall@5']:.3f}" for a in ("hybrid", "headsup", "oracle")))
    l2 = read(out / "layer2/summary.json")
    print(f"{'2 STALE':22} {'interference':18} {12:4}   " +
          "  ".join(f"{a} {l2[a]['interference']}/{l2[a]['runs']}" for a in CONDITIONS))
    l3 = read(out / "results" / f"swebench_{store}.json")
    label = "3 Lite" if l3["n"] == 114 else "3 Lite (partial)"
    print(f"{label:22} {'file acc@5':18} {l3['n']:4}   " +
          "  ".join(f"{a} {l3['arms'][a]['acc@5']:.3f}" for a in ("hybrid", "headsup")))
    for suffix, (model, _, arms) in MODELS.items():
        if suffix in missing:
            print(f"4 {model:20} incomplete, no score")
            continue
        data = read(out / "results" / f"layer4_lite_{store}{suffix}.json")
        print(f"4 {model:20} {'function recall@5':18} {data['eligible']:4}   " +
              "  ".join(f"{a} {data['arms'][a]['fn_recall@5']:.3f}" for a in arms))


def stage(out, fresh):
    # The CLIs use paths relative to __file__ and resume existing logs. Keep all
    # their writes in a distinct directory, even when regrading published diffs.
    for name in ("layer2", "layer4", "results"):
        (out / name).mkdir(parents=True)
    for script in E.glob("*.py"):
        shutil.copyfile(script, out / script.name)
    shutil.copyfile(E / "layer4/share.json", out / "layer4/share.json")
    if fresh:
        for name in ("instances/django.jsonl", "results/realstale_batch.jsonl"):
            path = Path("vendor/STALE-bench") / name
            (out.parent / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, out.parent / path)
        path = Path("data/swebench") / PINS["swebench"]["file"]
        (out.parent / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, out.parent / path)
    else:
        for name in ("layer2/instances.json", "layer2/briefings.json", "layer2/runs.jsonl",
                     "results/swebench_sqlite_per_instance.jsonl"):
            shutil.copyfile(E / name, out / name)
        for path in (E / "layer4").glob("runs_lite_sqlite*.jsonl"):
            shutil.copyfile(path, out / "layer4" / path.name)


def evaluate(fresh, store, shards):
    if fresh:
        print("This takes hours. Codex CLI uses your ChatGPT login for both model runs and Layer 2.")
        if not (shutil.which("codex.cmd") or shutil.which("codex")):
            raise ValueError("Install and sign in to the Codex CLI before eval-fresh")
        if store == "sqlite" and not (DATA / "headsup.sqlite").is_file():
            raise ValueError("Run index before eval-fresh")
    else:
        store = "sqlite"  # The published SWE-bench runs are SQLite only.
        for tag in L1:
            check_layer1(tag)
        check_layer2(E / "layer2")
        layer1_report()

    if not (V / "django/.git").exists():
        raise ValueError("Run setup first. Regrading needs the Django Git history.")
    DATA.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="fresh-" if fresh else "replay-", dir=DATA))
    out = work / "eval"
    print("Run directory:", work)
    stage(out, fresh)
    # Import headsup from the original project, which holds the indexed store.
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONUTF8="1")

    def runner(script, *args):
        run(sys.executable, "-B", f"eval/{script}.py", *args, cwd=work, env=env)

    flags = ("--store", store)
    lite = ("--split", "lite", *flags)
    missing = set()
    l4 = out / "layer4"
    gold = l4 / f"gold_lite_{store}"
    print("Frozen dev share:", frozen_share())
    if not fresh:
        for suffix in MODELS:
            try:
                check_layer4(l4 / f"runs_lite_sqlite{suffix}.jsonl", suffix)
            except (OSError, ValueError, KeyError) as exc:
                print("FAIL", MODELS[suffix][0], exc)
                missing.add(suffix)
        if len(missing) < len(MODELS):
            source = GOLD
            if not source.is_dir():
                source = RESTORED_GOLD
                if len(list(source.glob("*.json"))) < 114:
                    restore_gold(source)
            shutil.copytree(source, gold)
            if len(list(gold.glob("*.json"))) < 114:
                restore_gold(gold)
            check_gold(gold)

    # Give the unchanged runners their own Django worktree and scratch paths.
    django = work / "vendor/django"
    django.parent.mkdir(exist_ok=True)
    run("git", "worktree", "add", "--detach", django, PINS["django_snapshot"], cwd=V / "django")
    try:
        if fresh:
            runner("run_layer1", *flags)
            runner("run_swebench", "run", *lite)
            for k in range(shards):
                runner("build_contexts", *lite, "--shard", f"{k}/{shards}")
            check_gold(gold)
            check_roster([p.stem for p in (l4 / f"inputs_lite_{store}").glob("*.json")])
            for suffix, (_, _, arms) in MODELS.items():
                runner("run_layer4", "run", *lite, "--arms", ",".join(arms), *(["--replication"] if suffix else []))
                check_layer4(l4 / f"runs_lite_{store}{suffix}.jsonl", suffix)
            runner("run_layer2", "prepare", *flags)
            runner("run_layer2", "run")
        else:
            (work / "vendor/l2").mkdir()
            runner("run_layer2", "regrade")
        check_layer2(out / "layer2")
        runner("run_layer2", "report")
    finally:
        run("git", "worktree", "remove", django, cwd=V / "django")
    runner("run_swebench", "report", *flags)
    for suffix in MODELS:
        if suffix not in missing:
            runner("run_layer4", "report", *lite, *(["--replication"] if suffix else []))
    partial = False
    try:
        check_layer3(out / "results" / f"swebench_{store}_per_instance.jsonl")
    except (KeyError, ValueError) as exc:
        print("FAIL Layer 3", exc)
        partial = True
    summary(out, store, fresh, missing)
    return int(partial or bool(missing))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default="data",
                        choices=("data", "index", "eval", "eval-fresh", "verify", "live", "ui"))
    parser.add_argument("--store", default=os.getenv("STORE", "sqlite"), choices=("sqlite", "hydradb"))
    parser.add_argument("--shards", type=int, default=os.getenv("SHARDS", "2"))
    args = parser.parse_args()
    if args.store not in ("sqlite", "hydradb") or not 1 <= args.shards <= 114:
        parser.error("Use STORE=sqlite or hydradb and SHARDS between 1 and 114")
    flags = ("--store", args.store)
    if args.target == "data":
        fetch()
    elif args.target == "verify":
        return verify()
    elif args.target == "index":
        run(sys.executable, "scripts/index_django.py", *flags)
        run(sys.executable, "scripts/ingest_changes.py", *flags)
    elif args.target == "live":
        run(sys.executable, "scripts/live_repo.py", "hydra-db/selfgraph", *flags)
    elif args.target == "ui":
        run(sys.executable, "-m", "headsup.web", *flags)
    else:
        sys.path[:0] = [str(E), str(ROOT)]
        return evaluate(args.target == "eval-fresh", args.store, args.shards)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"FAIL: {exc}")
