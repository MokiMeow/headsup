"""Offline regression tests. Run with python -B -m unittest scripts.test_replay."""
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import call, patch

from scripts import cost_table as cost
from scripts import fetch_data as driver


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.lite = driver.E / "layer4/runs_lite_sqlite.jsonl"
        self.sg = driver.E / "layer4" / driver.SGLOC
        self.row = dict(instance_id="django__django-10914", arm="headsup",
                        model="gpt-6.1-sol", effort="low", status="ok")

    def verify_with(self, path, records):
        original = driver.saved
        output = io.StringIO()
        with patch.object(driver, "saved", side_effect=lambda p: records if p == path else original(p)), \
                patch.object(driver, "before", return_value=None), redirect_stdout(output):
            status = driver.verify()
        return status, output.getvalue()

    def test_partial_is_valid(self):
        status, output = self.verify_with(self.lite, [self.row, dict(self.row, arm="vector", status="error")])
        self.assertEqual(status, 0, output)
        self.assertIn("partial (2 of 456)", output)
        self.assertIn("order unverified", output)

    def test_integrity_errors_fail_even_in_short_logs(self):
        sg_row = dict(self.row, instance_id=next(iter(driver.sgloc_ids())))
        for path, row in ((self.lite, self.row), (self.sg, sg_row)):
            for records, problem in (([row, row], "duplicates"), ([dict(row, model="other")], "Expected gpt"),
                                     ([dict(row, arm="other")], "unexpected")):
                with self.subTest(path=path.name, problem=problem):
                    status, output = self.verify_with(path, records)
                    self.assertEqual(status, 1)
                    self.assertIn(problem, output)

    def test_duplicate_issue_in_partial_rank_log(self):
        path = driver.E / "results/swebench_sqlite_per_instance.jsonl"
        status, output = self.verify_with(path, [self.row, self.row])
        self.assertEqual(status, 1)
        self.assertIn("Duplicate Lite instance IDs", output)

    def test_late_protocol_fails(self):
        with patch.object(driver, "git", side_effect=["newer", "older", "false"]), \
                patch.object(driver.subprocess, "run") as command:
            command.return_value.returncode = 1
            with self.assertRaisesRegex(ValueError, "does not strictly precede"):
                driver.before("protocol", "result")
            self.assertEqual(command.call_args.args[0], ["git", "merge-base", "--is-ancestor", "newer", "older"])


class CrossCodeEvalTests(unittest.TestCase):
    def test_exact_task_arm_coverage(self):
        path = driver.E / driver.CC_RUNS
        self.assertIn("400 per arm", driver.check_layer6(path))
        records = driver.rows(path)
        first = records[0]
        for replacement, error in (([], "missing"), ([records[1]], "duplicates"),
                                   ([dict(first, model="other")], "Expected gpt-6.1-sol"),
                                   ([dict(first, arm="other")], "unexpected"),
                                   ([dict(first, task_id="other")], "unexpected")):
            with self.subTest(error=error), patch.object(driver, "rows", return_value=replacement + records[1:]):
                with self.assertRaisesRegex(ValueError, error):
                    driver.check_layer6(path)

    def test_result_commit_required_and_strictly_later(self):
        for result, error in (("", "Need a committed"), ("same", "strictly precede")):
            with patch.object(driver, "git", side_effect=["same", result, "false"]), \
                    self.assertRaisesRegex(ValueError, error):
                driver.before("PREREG_CCEVAL.md", driver.CC_RUNS, required=True)

    def test_cached_data_and_regenerated_lists(self):
        # Run the real helper with a fully cached synthetic repository. No gh or clone.
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            folder = data / "cceval"
            (folder / "src/.git").mkdir(parents=True)
            (folder / "LICENSES").mkdir()
            (folder / "python").mkdir()
            line = json.dumps({"metadata": {"task_id": "one", "repository": "cached"}}).encode()
            hashes = {}
            for name in driver.CC_HASHES:
                (folder / "python" / name).write_bytes(line)
                hashes[name] = hashlib.sha256(line).hexdigest()
            frozen = {"test400.json": '["one"]', "dev100.json": "[]", "repo_status.json": '{"cached":{"ok":true}}'}
            for name, content in frozen.items():
                (folder / name).write_text(content, encoding="utf-8", newline="")
            with patch.object(driver, "DATA", data), patch.object(driver, "CC_HASHES", hashes), \
                    patch.object(driver, "git", return_value=driver.CC_REV), \
                    patch.object(driver, "committed_cc", side_effect=frozen.__getitem__):
                driver.fetch_cceval()
                frozen["dev100.json"] = '["other"]'
                with self.assertRaisesRegex(ValueError, "dev100.json differs"):
                    driver.fetch_cceval()
                self.assertEqual(driver.read(folder / "dev100.json"), [])
                for name in hashes:
                    path = folder / "python" / name
                    path.write_bytes(b"corrupt")
                    with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                        driver.fetch_cceval()
                    path.write_bytes(line)

    def test_fresh_repos_use_frozen_revisions_in_private_clones(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            inputs = work / "inputs"
            (inputs / "python").mkdir(parents=True)
            (inputs / "test400.json").write_text('["one"]', encoding="utf-8", newline="")
            name = "owner-repo-123abcd"
            line = json.dumps({"metadata": {"task_id": "one", "repository": name}})
            (inputs / "python/line_completion.jsonl").write_text(line, encoding="utf-8", newline="")
            status = json.dumps({name: {"repo": "owner/repo", "ok": True}})
            dest = work / "vendor/cceval-repos" / name
            with patch.object(driver, "V", work / "cache"), patch.object(driver, "run") as run, \
                    patch.object(driver, "committed_cc", return_value=status):
                driver.stage_cc_repos(work, inputs)
                self.assertEqual(run.call_args_list, [
                    call("git", "clone", "-q", "--no-checkout", "--filter=blob:none",
                         "https://github.com/owner/repo.git", dest),
                    call("git", "checkout", "-q", "--detach", "123abcd", cwd=dest),
                ])

    def test_replay_and_fresh_are_isolated(self):
        for fresh in (False, True):
            with self.subTest(fresh=fresh), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(driver, "CC_HASHES", {}), patch.object(driver, "stage_cc_repos") as repos, \
                    patch.object(driver, "run") as run, patch.object(driver, "check_layer6") as check, \
                    redirect_stdout(io.StringIO()):
                work = Path(tmp)
                out = work / "eval"
                driver.run_layer6(out, fresh=fresh)
                log = out / driver.CC_RUNS
                check.assert_called_once_with(log)
                self.assertTrue((work / "headsup/store.py").is_file())
                py = driver.sys.executable
                commands = []
                if fresh:
                    self.assertFalse(log.exists())
                    repos.assert_called_once_with(work, work / "data/cceval")
                    commands.extend([
                        call(py, "-B", "eval/cceval_ctx.py", "--part", "test", cwd=work),
                        call(py, "-B", "eval/cceval_ctx.py", "--part", "test", "--no-edges", cwd=work),
                        call(py, "-B", "eval/run_cceval.py", "run", "--arms",
                             ",".join(driver.CC_ARMS), cwd=work),
                    ])
                else:
                    repos.assert_not_called()
                    self.assertEqual(log.read_bytes(), (driver.E / driver.CC_RUNS).read_bytes())
                commands.append(call(py, "-B", "eval/run_cceval.py", "report", cwd=work))
                self.assertEqual(run.call_args_list, commands)


class CostTests(unittest.TestCase):
    def test_nearest_rank_and_missing_values(self):
        self.assertEqual(cost.stats([None, None]), "not recorded")
        self.assertEqual(cost.stats([0, None, 1]), "0.5 / 1 (n=2)")
        self.assertEqual(cost.stats(range(1, 11)), "5.5 / 9")

    def test_retry_counts_both_attempts_once(self):
        record = {"usage": {"input_tokens": 7, "output_tokens": 3}, "seconds": 2,
                  "seconds_total": 5, "first_attempt": {"usage": {"input_tokens": 5}, "seconds": 3}}
        self.assertEqual(cost.measurement(record, 0.2), (12, None, 5, 0.2))

    def test_p95_is_not_p90(self):
        data = {"n_queries": 1, "arms": {"graph": {"p50_ms": 150, "p95_ms": 750}}}
        self.assertIn("0.15 / not recorded", next(cost.summary(data, None)))
