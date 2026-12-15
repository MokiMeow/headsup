"""Pinned input fetcher and shared target driver for Make and Windows PowerShell."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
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
SGLOC = "runs_sgloc_sqlite.jsonl"
CC_ARMS = ("vector", "headsup", "none", "graph_only", "headsup_noedges")  # last one: declared ablation
CC_RUNS = "layer6/runs_test.jsonl"
CC_REPORT = "results/layer6_cceval.json"
CC_REV = "40c68d2b7ca2a8eae95d901ac80e6a540a84a53d"
CC_ARCHIVE_SHA256 = "d65c0316f63df3434deac3b67ae95478cbe00c706c14ff1a91e1173619962b88"
CC_HASHES = {
    "line_completion.jsonl": "83bf1c627fa8b91d78425aa679417ed9ec02f9731ec1db54f585c65f61fa509c",
    "line_completion_rg1_openai_cosine_sim.jsonl": "ba324854ccb99486aaf485407258feba326a39fc69f29cd0ad87a2d286910714",
}
CC_LISTS = ("test400.json", "dev100.json")


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def rows(path):
    return [json.loads(line, object_pairs_hook=unique_keys)
            for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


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


def check_sha256(path, digest):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"SHA-256 mismatch in {path}. Move it aside and rerun data.")


def committed_cc(name):
    return git("show", f"HEAD:data/cceval/{name}")


def check_cc_list(folder, name):
    ids = read(folder / name)
    if ids != json.loads(committed_cc(name)):
        raise ValueError(f"{folder / name} differs from HEAD:data/cceval/{name}")
    return ids


def stage_cc_inputs(work):
    dest = work / "data/cceval"
    (dest / "python").mkdir(parents=True)
    for name, digest in CC_HASHES.items():
        source = DATA / "cceval/python" / name
        check_sha256(source, digest)
        shutil.copyfile(source, dest / "python" / name)
    return dest


def fetch_cceval():
    folder = DATA / "cceval"
    src = folder / "src"
    if not src.exists():
        run("git", "clone", "--no-checkout", "https://github.com/amazon-science/cceval", src)
        run("git", "checkout", "--detach", CC_REV, cwd=src)
    if not (src / ".git").exists() or git("rev-parse", "HEAD", cwd=src) != CC_REV:
        raise ValueError(f"Expected {src} at {CC_REV}. Move it aside and rerun data.")
    if not (folder / "LICENSES").is_dir() or any(not (folder / "python" / n).is_file() for n in CC_HASHES):
        archive = src / "data/crosscodeeval_data.tar.xz"
        check_sha256(archive, CC_ARCHIVE_SHA256)
        with tarfile.open(archive, "r:xz") as tar:
            tar.extractall(folder, filter="data")

    # The helper rewrites status and both lists. Reproduce the original
    # availability decisions in scratch space, even on an empty vendor checkout.
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        dest = stage_cc_inputs(work)
        (dest / "repo_status.json").write_text(committed_cc("repo_status.json"), encoding="utf-8", newline="")
        (work / "scripts").mkdir()
        script = "scripts/fetch_cceval.py"
        shutil.copyfile(ROOT / script, work / script)
        run(sys.executable, "-B", script, cwd=work)
        for name in CC_LISTS:
            check_cc_list(dest, name)
            check_cc_list(folder, name)
    print("Verified CrossCodeEval", CC_REV, "Python SHA-256 pins and both task lists against HEAD")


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
    fetch_cceval()


def coverage(n, total):
    if n > total:
        raise ValueError(f"Expected at most {total}, got {n}")
    return "complete" if n == total else f"partial ({n} of {total})"


def saved(path):
    return rows(path) if path.exists() else []


def check_roster(ids, *, partial=False):
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate Lite instance IDs")
    if partial and len(ids) < 114:
        if any(not re.fullmatch(r"django__django-\d+", i) for i in ids):
            raise ValueError("Unexpected Lite instance ID")
        return
    digest = hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()
    if digest != PINS["swebench"]["django_ids_sha256"]:
        raise ValueError(f"{len(ids)} entries, {len(set(ids))} distinct IDs, expected the 114 pinned Lite Django IDs")


def check_pairs(records, field, arm, arms, ids, *, partial=False):
    actual = Counter((r[field], r[arm]) for r in records)
    expected = {(i, a) for i in ids for a in arms}
    duplicates = len(records) - len(actual)
    if actual.keys() - expected or duplicates or (not partial and set(actual) != expected):
        raise ValueError(f"{len(records)}/{len(expected)} rows, {len(expected - actual.keys())} missing, "
                         f"{duplicates} duplicates, {len(actual.keys() - expected)} unexpected")


def check_layer2(folder, *, partial=False):
    instances = read(folder / "instances.json")
    ids = {i["id"] for i in instances}
    if len(instances) != 12 or len(ids) != 12 or set(read(folder / "briefings.json")) != ids:
        raise ValueError("Expected 12 distinct tasks with matching briefings")
    records = saved(folder / "runs.jsonl")
    check_pairs(records, "id", "cond", CONDITIONS, ids, partial=partial)
    model, effort, _ = MODELS[""]
    # The original pilot saved effort but omitted the model name.
    if any(r.get("model", model) != model or r["effort"] != effort for r in records):
        raise ValueError("Unexpected Layer 2 model or effort")
    if any("b_patch" not in r for r in records):
        raise ValueError("Missing saved patch")
    return coverage(len(records), 12 * len(CONDITIONS))


def check_layer3(path, *, partial=False):
    records = saved(path)
    check_roster([r["instance_id"] for r in records], partial=partial)
    arms = {"bm25", "dense", "hybrid", "graph", "graph_control", "headsup", "headsup_control"}
    if any(set(r["rank"]) != arms for r in records):
        raise ValueError("Expected ranks for all seven retrieval arms")
    return coverage(len(records), 114)


def check_model(records, model, effort):
    if any((r["model"], r["effort"]) != (model, effort) or not r["status"] for r in records):
        raise ValueError(f"Expected {model} at {effort} effort and a status for each row")


def check_layer4(path, suffix, *, partial=False):
    model, effort, arms = MODELS[suffix]
    records = saved(path)
    ids = {r["instance_id"] for r in records}
    check_pairs(records, "instance_id", "arm", arms, ids, partial=partial)
    check_model(records, model, effort)
    check_roster(ids, partial=partial)
    return coverage(len(records), 114 * len(arms))


def sgloc_ids():
    roster = rows(DATA / "sgloc/instances.jsonl")
    ids = {r["instance_id"] for r in roster}
    if len(ids) != 425 or len(roster) != len(ids):
        raise ValueError("Expected 425 distinct SelfGraph issues")
    return ids


def check_layer5(path):
    return validate_sgloc(saved(path))


def validate_sgloc(records):
    model, effort, arms = MODELS[""]
    ids = sgloc_ids()
    check_pairs(records, "instance_id", "arm", arms, ids, partial=True)
    check_model(records, model, effort)
    return coverage(len(records), len(ids) * len(arms))


def check_layer6(path):
    records = rows(path)
    roster = check_cc_list(DATA / "cceval", "test400.json")
    if len(roster) != 400 or len(set(roster)) != 400:
        raise ValueError("Expected 400 distinct CrossCodeEval tasks")
    check_pairs(records, "task_id", "arm", CC_ARMS, roster)
    check_model(records, *MODELS[""][:2])
    return f"complete ({len(roster)} per arm, {len(records)} total)"


def check_gold(folder, *, partial=False):
    gold = [read(p) for p in folder.glob("*.json")]
    check_roster([g["instance_id"] for g in gold], partial=partial)
    eligible = sum(any(s["kind"] == "function" for scopes in g["gold_scopes"].values() for s in scopes)
                   for g in gold)
    if eligible > 102 or len(gold) - eligible > 12 or not all(g["gold_files"] for g in gold):
        raise ValueError(f"Inconsistent Lite gold, {eligible} eligible of {len(gold)} labels")
    return coverage(len(gold), 114)


def frozen_share():
    share = read(E / "layer4/share.json")
    if (share["split"], share["n"], share["chosen"]) != ("dev", 20, 0.67):
        raise ValueError("Expected share 0.67 from the preregistered 20 completed dev instances")
    return share


def check_layer1(tag, *, partial=False):
    base = E / "results" / f"layer1_{tag}"
    summary_path = base.with_suffix(".json")
    raw_path = base.with_name(base.name + "_per_query.json")
    if partial and not (summary_path.exists() and raw_path.exists()):
        return coverage(0, 205)
    summary = read(summary_path)
    raw = read(raw_path)
    ids = set(raw["headsup"])
    if (summary["n_queries"] != len(ids) or (not partial and len(ids) != 205) or len(raw) != 10
            or set(raw) != set(summary["arms"]) or any(set(r) != ids for r in raw.values())):
        raise ValueError("Expected matching query IDs and counts across 10 arms")
    return coverage(len(ids), 205)


def before(protocol, result, *, required=False):
    def first(path):
        commits = git("log", "--reverse", "--format=%H", "--", f"eval/{path}").splitlines()
        return commits[0] if commits else None

    a, b = first(protocol), first(result)
    if not a or git("rev-parse", "--is-shallow-repository") == "true":
        raise ValueError(f"Need full Git history and a committed eval/{protocol}")
    if not b:
        if required:
            raise ValueError(f"Need a committed eval/{result}")
        return None
    if a == b or subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=ROOT).returncode:
        raise ValueError(f"{a[:8]} does not strictly precede {b[:8]}")
    return f"{a[:8]} before {b[:8]}"


def verify():
    failures = 0
    print("Saved runs only. Coverage counts recorded attempts, including model errors.")

    def check(label, fn, *args, kind="PASS", **kwargs):
        nonlocal failures
        try:
            detail = fn(*args, **kwargs)
        except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
            failures += 1
            print("FAIL", label, "-", exc)
        else:
            if fn is before and detail is None:
                print("SKIP", label, "- no committed result, order unverified")
            else:
                print(kind, label, detail if isinstance(detail, str) else "")

    def measure(label, fn, *args, **kwargs):
        check(label, fn, *args, kind="COVERAGE", **kwargs)

    def exists(path):
        if not path.is_file() or not path.stat().st_size:
            raise ValueError("absent or empty")

    protocols = {}
    for tag in L1:
        measure(f"Layer 1 {tag} queries", check_layer1, tag, partial=True)
        for suffix in ("", "_per_query"):
            protocols[f"results/layer1_{tag}{suffix}.json"] = "PREREG.md"
    check("saved SelfGraph snapshot", exists, LIVE)

    def pilot_artifacts():
        exists(E / "layer2/summary.json")
        for task in read(E / "layer2/instances.json"):
            exists(E / "layer2" / f"A_{task['name']}.patch")
        if len(rows(E / "layer2/runs_v0.jsonl")) != 2:
            raise ValueError("Expected two excluded prompt trials")

    check("Layer 2 change A patches and excluded trials", pilot_artifacts)
    measure("Layer 2 task/condition pairs", check_layer2, E / "layer2", partial=True)
    measure("Layer 3 Lite issues", check_layer3, E / "results/swebench_sqlite_per_instance.jsonl", partial=True)
    check("Layer 4 share.json", frozen_share)
    measure("Layer 4 Lite gold", check_gold, GOLD if GOLD.exists() else RESTORED_GOLD, partial=True)
    protocols["layer2/runs_v0.jsonl"] = "PREREG_LAYER2.md"
    protocols["layer2/runs.jsonl"] = "PREREG_LAYER2.md"
    protocols["results/swebench_sqlite_per_instance.jsonl"] = "PREREG_SWEBENCH.md"
    for suffix, (model, _, _) in MODELS.items():
        result = f"layer4/runs_lite_sqlite{suffix}.jsonl"
        measure(f"Layer 4 {model} issue/arm pairs", check_layer4, E / result, suffix, partial=True)
        protocols[result] = "PREREG_LAYER4.md"
    measure("Layer 5 SelfGraph issue/arm pairs", check_layer5, E / "layer4" / SGLOC)
    protocols[f"layer4/{SGLOC}"] = "PREREG_SGLOC.md"
    measure("Layer 6 CrossCodeEval task/arm pairs", check_layer6, E / CC_RUNS)
    protocols[CC_RUNS] = "PREREG_CCEVAL.md"
    for result, protocol in protocols.items():
        check(f"{protocol} before {result}", before, protocol, result, required=result == CC_RUNS)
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


def restore_gold(dest, split="lite", needed=None):
    # Gold is gitignored. Reuse the grader's AST logic on just the changed files.
    from build_contexts import gold_scopes
    if split == "sgloc":
        import sgloc
        items = sgloc.instances()
        repo = sgloc.SRC if sgloc.SRC.is_dir() else V / "selfgraph"
    else:
        from run_swebench import instances
        items = instances("lite")
        repo = V / "django"

    print(f"Restoring missing {split} labels from base commits (no retrieval or inference).", flush=True)
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for item in items:
            iid = item["instance_id"]
            target = dest / f"{iid}.json"
            if target.exists() or (needed is not None and iid not in needed):
                continue
            tree = (Path(tmp) / iid).resolve()
            # SelfGraph fixes can add files that did not exist in the base tree.
            if split == "sgloc":
                present = git("ls-tree", "-r", "--name-only", item["base_commit"], "--", *item["gold"],
                              cwd=repo).splitlines()
            for path in item["gold"]:
                if split == "sgloc" and path not in present:
                    continue
                source = (tree / path).resolve()
                if not source.is_relative_to(tree):
                    raise ValueError(f"Invalid gold path {path}")
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(subprocess.check_output(
                    ["git", "show", f"{item['base_commit']}:{path}"], cwd=repo))
            record = {"instance_id": iid, "gold_files": item["gold"],
                      "gold_scopes": gold_scopes(tree, item["patch"])}
            target.write_text(json.dumps(record), encoding="utf-8", newline="")


def report_layer5(out):
    # The grader writes a JSON summary relative to its own path. Stage a snapshot
    # so the published files stay untouched even when running this target alone.
    source = E / "layer4" / SGLOC
    if not source.is_file() or not source.stat().st_size:
        print(f"SKIP Layer 5: no saved eval/layer4/{SGLOC}")
        return
    dest = out / "layer4"
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest / SGLOC)
    records = rows(dest / SGLOC)
    status = validate_sgloc(records)
    print(f"Layer 5 SelfGraph replay: {status} issue/arm pairs", flush=True)
    gold = dest / "gold_sgloc_sqlite"
    cached = E / "layer4" / gold.name
    # The grader uses all labels it finds. Extra cached labels for issues with
    # no logged attempts must not change a partial replay on another machine.
    attempted = {r["instance_id"] for r in records}
    gold.mkdir()
    missing = set()
    for iid in attempted:
        path = cached / f"{iid}.json"
        if path.is_file():
            shutil.copyfile(path, gold / path.name)
        else:
            missing.add(iid)
    if missing:
        restore_gold(gold, "sgloc", missing)
    for iid in attempted:
        if read(gold / f"{iid}.json")["instance_id"] != iid:
            raise ValueError(f"Mismatched SelfGraph label for {iid}")
    print(f"Layer 5 attempted issues: {coverage(len(attempted), 425)}. Missing answers on these count as misses.")
    shutil.copyfile(E / "run_layer4.py", out / "run_layer4.py")
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, (ROOT, E))), PYTHONUTF8="1")
    run(sys.executable, "-B", "eval/run_layer4.py", "report", "--split", "sgloc", cwd=out.parent, env=env)
    result = read(out / "results/layer4_sgloc_sqlite.json")
    scores = "  ".join(f"{a} {m['fn_recall@5']:.3f}" for a, m in result["arms"].items())
    return f"5 SelfGraph {status}  function recall@5  n={result['eligible']}  {scores}"


def stage_cc_repos(work, inputs):
    # cceval_ctx force-checks out each repo and removes the current file.
    # Give it private clones, including when the original fetcher cached a repo.
    ids = set(read(inputs / "test400.json"))
    names = set()
    with (inputs / "python/line_completion.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            meta = json.loads(line)["metadata"]
            if meta["task_id"] in ids:
                names.add(meta["repository"])
    status = json.loads(committed_cc("repo_status.json"))
    repos = work / "vendor/cceval-repos"
    repos.mkdir(parents=True)
    for name in sorted(names):
        stem, sha = name.rsplit("-", 1)
        repo = status[name]["repo"]
        if (not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or repo.replace("/", "-") != stem
                or not re.fullmatch(r"[0-9a-f]{7,40}", sha)):
            raise ValueError(f"Invalid CrossCodeEval repository or revision: {name}")
        cached = V / "cceval-repos" / name
        if (cached / ".git").exists():
            run("git", "clone", "-q", "--no-checkout", "--shared", cached, repos / name)
        else:
            run("git", "clone", "-q", "--no-checkout", "--filter=blob:none",
                f"https://github.com/{repo}.git", repos / name)
        run("git", "checkout", "-q", "--detach", sha, cwd=repos / name)


def compare_layer6(expected, actual, path="Layer 6"):
    """Check every reported metric and identify the first difference."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        changed = expected.keys() ^ actual.keys()
        if changed:
            raise ValueError(f"{path} fields differ: {sorted(changed)}")
        for key, value in expected.items():
            compare_layer6(value, actual[key], f"{path}.{key}")
    elif actual != expected:
        raise ValueError(f"{path} differs from committed report: expected {expected}, got {actual}")


def run_layer6(out, *, fresh=False):
    work = out.parent
    inputs = stage_cc_inputs(work)
    for name in CC_LISTS:
        shutil.copyfile(DATA / "cceval" / name, inputs / name)
        check_cc_list(inputs, name)
    (out / "layer6").mkdir(parents=True)
    for name in ("cceval_ctx.py", "run_cceval.py", "run_layer4.py", "run_layer1.py"):
        shutil.copyfile(E / name, out / name)
    # store.py derives the SQLite path from its own location.
    (work / "headsup").mkdir()
    for script in (ROOT / "headsup").glob("*.py"):
        shutil.copyfile(script, work / "headsup" / script.name)
    if fresh:
        stage_cc_repos(work, inputs)
        run(sys.executable, "-B", "eval/cceval_ctx.py", "--part", "test", cwd=work)
        run(sys.executable, "-B", "eval/cceval_ctx.py", "--part", "test", "--no-edges", cwd=work)
        run(sys.executable, "-B", "eval/run_cceval.py", "run", "--arms", ",".join(CC_ARMS), cwd=work)
    else:
        shutil.copyfile(E / CC_RUNS, out / CC_RUNS)
    print("Layer 6 CrossCodeEval", check_layer6(out / CC_RUNS))
    run(sys.executable, "-B", "eval/run_cceval.py", "report", cwd=work)
    if not fresh:
        compare_layer6(read(E / CC_REPORT), read(out / CC_REPORT))
        print("Layer 6 replay matches the committed report")


def summary(out, store, fresh, missing, layer5):
    print("\nSummary (fresh inference)" if fresh else "\nSummary (saved replay)")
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
    if layer5:
        print(layer5)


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
        print("Fresh inference (Layers 1 to 4 only). This takes hours and uses your ChatGPT login.", flush=True)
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
            status = check_layer4(l4 / f"runs_lite_sqlite{suffix}.jsonl", suffix, partial=True)
            if status != "complete":
                print("Layer 4", MODELS[suffix][0], status, "issue/arm pairs, no score")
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
    print("Layer 3 Lite issues", check_layer3(out / "results" / f"swebench_{store}_per_instance.jsonl",
                                             partial=not fresh))
    layer5 = None
    if not fresh:
        layer5 = report_layer5(out)
        run_layer6(out)
    summary(out, store, fresh, missing, layer5)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default="data",
                        choices=("data", "index", "eval", "layer5", "layer6", "eval-fresh", "eval-fresh-l6",
                                 "verify", "live", "ui"))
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
    elif args.target == "eval-fresh-l6":
        if not (shutil.which("codex.cmd") or shutil.which("codex")):
            raise ValueError("Install and sign in to the Codex CLI before eval-fresh-l6")
        work = Path(tempfile.mkdtemp(prefix="fresh-l6-", dir=DATA))
        print("Fresh Layer 6 inference, 2000 calls before retries. Run directory:", work, flush=True)
        run_layer6(work / "eval", fresh=True)
    else:
        sys.path[:0] = [str(E), str(ROOT)]
        if args.target != "eval-fresh":
            print("Replay of saved runs only. No fresh inference.", flush=True)
        if args.target == "layer5":
            with tempfile.TemporaryDirectory() as tmp:
                result = report_layer5(Path(tmp) / "eval")
                if result:
                    print(result)
            return
        if args.target == "layer6":
            with tempfile.TemporaryDirectory() as tmp:
                return run_layer6(Path(tmp) / "eval")
        return evaluate(args.target == "eval-fresh", args.store, args.shards)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"FAIL: {exc}")
