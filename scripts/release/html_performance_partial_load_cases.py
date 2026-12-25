"""中断した1組の測定を再開する場合の試行列と出力先を照合する。"""
from __future__ import annotations

import copy
from typing import cast
from unittest.mock import patch

import html_performance_worker_pairs as pairs
import verify_html_performance_evidence as gate
from html_performance_host_load_test_support import cpu_times
from html_performance_load_fixtures import LoadFixture


class PartialWorkerTest(LoadFixture):
    def test_incomplete_pair_rejects_worker_attempts_out_of_sample_order(self) -> None:
        expected = self.bundle.json("expected")
        report: gate.JsonObject = {"samples": [{"sample": 0}, {"sample": 1}]}
        first = copy.deepcopy(self.rows[0])
        first.update({"accepted": False, "reason": "host load exceeded limit", "loadRatioAfter": 0.3})
        cast(gate.JsonObject, first["hostLoad"])["cpuTimesDuring"] = cpu_times(30.0, 70.0)
        self._use_retry_attempts(first)
        attempts = cast(list[gate.JsonObject], self.order[0]["workerAttempts"])
        order = {**self.order[0], "workerLoads": [{"before": 0.1, "after": 0.2}] * 2}
        pairs.verify_cpu_worker_pair(
            self.bundle, expected, {**order, "workerAttempts": attempts[:3]}, report, sample_count=2,
        )
        for sequence in (self.rows[1::-1], [attempts[0], attempts[2], attempts[1]]):
            with self.subTest(first_sample=sequence[0]["sample"]), self.assertRaisesRegex(
                ValueError, "host-load retry order differs",
            ):
                pairs.verify_cpu_worker_pair(
                    self.bundle, expected, {**order, "workerAttempts": sequence}, report, sample_count=2,
                )

    def test_incomplete_pair_checks_the_saved_prefix_without_admitting_a_full_pair(self) -> None:
        expected = self.bundle.json("expected")
        report: gate.JsonObject = {"samples": [{"sample": 0}, {"sample": 1}]}
        order = {**self.order[0], "workerAttempts": self.rows[:2],
                 "workerLoads": [{"before": 0.1, "after": 0.2}] * 2}
        pairs.verify_cpu_worker_pair(self.bundle, expected, order, report, sample_count=2)
        with self.assertRaisesRegex(ValueError, "CPU host-load attempts missing"):
            pairs.verify_cpu_worker_pair(self.bundle, expected, order, report)
        with self.assertRaisesRegex(ValueError, "host-load retry order differs"):
            pairs.verify_cpu_worker_pair(self.bundle, expected,
                                         {**order, "workerAttempts": [self.rows[0]] * 2},
                                         report, sample_count=2)
        (self.raw_root / "1" / "stdout.raw").write_text('{"sample": 1, "changed": true}', encoding="utf8")
        with self.assertRaisesRegex(ValueError, "worker stdout differs"):
            pairs.verify_cpu_worker_pair(self.bundle, expected, order, report, sample_count=2)

    def test_partial_manifest_may_contain_only_the_first_two_worker_samples(self) -> None:
        expected = self.bundle.json("expected")
        cast(gate.JsonObject, expected["catalogCondition"])["condition_id"] = "condition"
        expected.update({"reportPins": [], "fixture_sha256": "input",
                         "provenance": {"environment_sha256": "context"}})
        output = "/original/candidate-0.json"
        for row in self.rows[:2]:
            lifecycle = cast(gate.JsonObject, row["lifecycle"])
            cast(list[str], lifecycle["argv"])[4] = output
            row["attemptRecord"] = {k: copy.deepcopy(v) for k, v in row.items() if k != "attemptRecord"}
        order = {**self.order[0], "pair_index": 0, "arm": "candidate", "output": output,
                 "workerAttempts": self.rows[:2], "workerLoads": [{"before": 0.1, "after": 0.2}] * 2}
        report: gate.JsonObject = {"pair_index": 0, "measurement_executed": True,
                                   "sample_count": 2, "samples": [{"sample": 0}, {"sample": 1}]}
        manifest: gate.JsonObject = {"order": [], "condition_id": "condition", "measurement_executed": True,
                                     "measurement_status": "fixedReference", "input_sha256": "input",
                                     "environment_sha256": "context",
                                     "incompletePair": {"order": order, "report": report}}
        with patch.object(gate, "_validate_report", return_value=("candidate", report["samples"])):
            pairs.verify_partial_worker_pairs(self.bundle, expected, manifest)
            order["output"] = "/relocated/candidate-0.json"
            with self.assertRaisesRegex(ValueError, "lifecycle/argv"):
                pairs.verify_partial_worker_pairs(self.bundle, expected, manifest)
            order["pair_index"] = 1
            with self.assertRaisesRegex(ValueError, "incomplete worker pair order differs"):
                pairs.verify_partial_worker_pairs(self.bundle, expected, manifest)

    def test_resumed_worker_argv_keeps_original_path_and_report_has_its_own_path(self) -> None:
        expected = self.bundle.json("expected")
        expected["fixedReferenceRef"] = {"path": "/fixed", "sha256": "a" * 64}
        output = "/original/reports/candidate-0.json"
        for row in self.rows:
            lifecycle = cast(gate.JsonObject, row["lifecycle"])
            cast(list[str], lifecycle["argv"])[4] = output
            row["attemptRecord"] = {k: copy.deepcopy(v) for k, v in row.items() if k != "attemptRecord"}
        order = {**self.order[0], "arm": "candidate", "output": "/resumed/reports/candidate-0.json",
                 "workerOutput": output}
        report: gate.JsonObject = {"samples": [{"sample": sample} for sample in range(5)]}
        saved = copy.deepcopy(order)
        pairs.verify_cpu_worker_pair(self.bundle, expected, order, report)
        self.assertEqual(order, saved)
        for changes in (
            {"arm": "reference"},
            {"output": "reports/candidate-0.json"},
            {"output": "/resumed/../reports/candidate-0.json"},
            {"output": "/resumed/reports/candidate-1.json"},
            {"workerOutput": "/resumed/reports/candidate-0.json"},
            {"workerOutput": "reports/candidate-0.json"},
            {"workerOutput": "/original/../reports/candidate-0.json"},
            {"workerOutput": "/original/elsewhere/candidate-0.json"},
        ):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "resumed worker output"):
                pairs.verify_cpu_worker_pair(self.bundle, expected, {**order, **changes}, report)
        with self.assertRaisesRegex(ValueError, "resumed worker output"):
            pairs.verify_cpu_worker_pair(self.bundle, {**expected, "fixedReferenceRef": None}, order, report)
        order["workerOutput"] = "/unrelated/reports/candidate-0.json"
        with self.assertRaisesRegex(ValueError, "lifecycle/argv"):
            pairs.verify_cpu_worker_pair(self.bundle, expected, order, report)

    def test_partial_pair_preserves_raw_worker_argv_and_cpu_contract(self) -> None:
        order = self.order[0]
        saved_report_path = "/original/candidate-0.json"
        order.update({"arm": "candidate", "pair_index": 0, "output": saved_report_path})
        for row in self.rows:
            lifecycle = cast(gate.JsonObject, row["lifecycle"])
            cast(list[str], lifecycle["argv"])[4] = saved_report_path
            row["attemptRecord"] = {k: copy.deepcopy(v) for k, v in row.items() if k != "attemptRecord"}
        report_pin = {"path": saved_report_path, "sha256": "a" * 64}
        report: gate.JsonObject = {
            "pair_index": 0, "measurement_executed": True, "sample_count": 5,
            "samples": [{"sample": i} for i in range(5)],
        }
        expected = self.bundle.json("expected")
        cast(gate.JsonObject, expected["catalogCondition"])["condition_id"] = "condition"
        expected.update({"reportPins": [report_pin], "fixture_sha256": "input",
                         "provenance": {"environment_sha256": "context"}})
        manifest: gate.JsonObject = {
            "order": self.order, "condition_id": "condition", "measurement_executed": True,
            "measurement_status": "fixedReference", "input_sha256": "input",
            "environment_sha256": "context",
        }
        original_json = self.bundle.json

        def read(reference: object) -> gate.JsonObject:
            return report if reference == report_pin else original_json(reference)

        with patch.object(self.bundle, "json", side_effect=read), \
                patch.object(gate, "_validate_report", return_value=("candidate", report["samples"])):
            pairs.verify_partial_worker_pairs(self.bundle, expected, manifest)
            relocated = "/relocated/candidate-0.json"
            order["output"] = relocated
            report_pin["path"] = relocated
            with self.assertRaisesRegex(ValueError, "lifecycle/argv"):
                pairs.verify_partial_worker_pairs(self.bundle, expected, manifest)
