from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from unittest.mock import patch

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_worker_condition import ConditionFixture
from html_production_observation_windows import ObservationWindows


class FragmentTest(ConditionFixture):
    def test_known_baseline_refusal_collects_and_requires_all_candidate_samples(self) -> None:
        (candidate_build, candidate_binary, snapshot, arms, expected, row,
         failed_attempts, failure) = self._known_navigation_collection_case()
        calls = {"baseline": 0, "candidate": 0}

        def collect_sample(
            build: typed_producer.ArmBuildResult, sample: int, _fixture: Path,
            _report_path: Path, _plan_path: Path, _width: int, _height: int,
            _scale: int, _root: Path, _environment: Mapping[str, str],
            _lifecycle: Path, attempts_directory: Path,
            failure_sink: Callable[[list[gate.JsonObject]], None] | None = None,
            *, batch_deadline: float | None = None, capture_runtime_execution: bool = False,
            windows: ObservationWindows | None = None,
        ) -> tuple[gate.JsonObject, dict[str, float], list[gate.JsonObject]]:
            self.assertFalse(capture_runtime_execution)
            self.assertIsNone(windows)
            if build is self.build:
                calls["baseline"] += 1
                if failure_sink is None:
                    raise AssertionError("baseline failure sink missing")
                failure_sink(failed_attempts)
                raise failure
            calls["candidate"] += 1
            attempts_directory.mkdir(parents=True, exist_ok=True)
            pin = producer.write(attempts_directory / f"attempt-{sample}.json", {
                "sample": sample, "actualExit": 0,
            })
            payload = self._worker_report_sample(expected)
            payload["catalog_condition"] = {
                "profile": "catalog-plan84", "condition_id": row["condition_id"],
                "case_id": row["case_id"], "state": row["state"],
                "operation_kind": row["operation_kind"],
                "operation_evidence_sha256": snapshot["sha256"],
            }
            return payload, {"before": 0.1, "after": 0.1}, [
                {"sample": sample, "attemptRecord": pin},
            ]

        with patch("html_production_pairs.collect_worker_sample", side_effect=collect_sample):
            collection = self._collect_condition(
                folder=self.root / "known-condition", candidate=candidate_build,
                candidate_binary=candidate_binary, snapshot=snapshot, arms=arms,
                expected=expected, row=row,
            )
        self.assertEqual(calls, {"baseline": 1, "candidate": 25})
        self.assertEqual([failure["status"] for failure in collection.failures],
                         ["nonComparable", "missing", "missing", "missing", "missing"])
        self.assertEqual(collection.actual_phase_records, len(gate.PHASES) * 25)
        self.assertEqual(len(collection.reports), 10)
        policy = producer._condition_measurement_policy(
            collection.reports, expected, collection.failures, collection.actual_phase_records)
        self.assertIs(policy["candidateOperationalPass"], True)
        self.assertEqual(policy["candidateSamples"], 25)
        candidate_missing = [p for p in collection.reports if p.name != "candidate-0.json"]
        with self.assertRaisesRegex(ValueError, "five candidate reports"):
            producer._condition_measurement_policy(
                candidate_missing, expected, collection.failures, collection.actual_phase_records)
