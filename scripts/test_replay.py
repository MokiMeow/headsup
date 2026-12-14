"""Offline regression tests. Run with python -B -m unittest scripts.test_replay."""
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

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

    def test_layer6_report_only(self):
        with patch.object(Path, "is_file", return_value=False), patch.object(driver, "run") as run, \
                redirect_stdout(io.StringIO()) as output:
            driver.report_layer6()
            run.assert_not_called()
            self.assertIn("SKIP Layer 6", output.getvalue())
        with patch.object(Path, "is_file", return_value=True), patch.object(driver, "run") as run, \
                redirect_stdout(io.StringIO()):
            driver.report_layer6()
            run.assert_called_once_with(driver.sys.executable, "-B", "eval/run_cceval.py", "report")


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
