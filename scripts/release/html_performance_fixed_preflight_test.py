"""固定基準と一致しない操作で高コストの計測処理を開始しない。"""
from __future__ import annotations

import subprocess
import unittest
from contextlib import nullcontext
from unittest.mock import patch

import html_performance_frozen_projection as fixed
import produce_html_performance_evidence as producer
import run_html_performance as runner
import verify_html_performance_evidence as gate


class FixedOperationPreflightTest(unittest.TestCase):
    def setUp(self) -> None:
        self.entries = [
            {"condition_id": f"sample/{index}", "operation_plan": {"index": index}}
            for index in range(84)
        ]
        self.rows = {entry["condition_id"]: {} for entry in self.entries}
        self.args = ["--repo", str(runner.ROOT), "--catalog-plan", "captures.json", "--fixed-reference"]
        self.enterContext(patch.object(runner, "installed_identity", return_value="identity"))
        self.run = self.enterContext(patch.object(
            subprocess, "run", return_value=subprocess.CompletedProcess([], 0)))
        self.locks = self.enterContext(patch.object(
            producer, "candidate_build_locks", return_value=nullcontext()))
        self.enterContext(patch.object(gate, "git", return_value="a" * 40))
        self.read = self.enterContext(patch.object(
            producer, "load_catalog_conditions", return_value=(self.entries, {}, {}, {})))
        self.enterContext(patch.object(fixed, "load_committed_reference", return_value=self.rows))
        self.compare = self.enterContext(patch.object(fixed, "read_fixed_measurements"))

    def test_mismatches_are_reported_together_before_any_build(self) -> None:
        def verify(_row: object, plan: dict[str, int]) -> None:
            if plan["index"] in (2, 83):
                raise ValueError("fixed reference fixture or operation differs from candidate")

        self.compare.side_effect = verify
        with self.assertRaisesRegex(ValueError, r"2/84.*sample/2, sample/83"):
            runner.run_mode("produce", self.args)
        self.assertEqual(self.compare.call_count, 84)
        self.run.assert_not_called()

    def test_complete_catalog_still_runs_the_unchanged_formal_producer(self) -> None:
        args = [*self.args, "--resume-batch", "tmp/closed"]
        self.assertEqual(runner.run_mode("produce", args), 0)
        self.locks.assert_called_once_with(runner.ROOT)
        self.read.assert_called_once_with(runner.ROOT, runner.ROOT / "captures.json")
        self.assertEqual(self.compare.call_count, 84)
        self.run.assert_called_once()
        self.assertEqual(self.run.call_args.args[0], runner._command("produce", args))

    def test_rejects_incomplete_and_repeated_conditions(self) -> None:
        self.entries[-1] = self.entries[0]
        with self.assertRaisesRegex(ValueError, "inventory"):
            runner.run_mode("produce", self.args)
        self.run.assert_not_called()

    def test_paired_measurements_do_not_use_the_fixed_reference(self) -> None:
        args = self.args[:-1]
        self.assertEqual(runner.run_mode("produce", args), 0)
        self.read.assert_not_called()
        self.compare.assert_not_called()
        self.run.assert_called_once()
