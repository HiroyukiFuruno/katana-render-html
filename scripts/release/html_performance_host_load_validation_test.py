"""CPU観測の再試行、部分計測、採取元の独立した回帰をまとめて実行する。"""
from __future__ import annotations

from typing import cast

import html_performance_host_load_validation as host
import verify_html_performance_evidence as gate
from html_performance_host_load_test_support import cpu_times
from html_performance_load_fixtures import LoadFixture, worker
from html_performance_load_sources_cases import (
    CurrentHostLoadPreflightTest as CurrentHostLoadPreflightTest,
)
from html_performance_partial_load_cases import PartialWorkerTest as PartialWorkerTest


class HostLoadValidationTest(LoadFixture):
    def test_complete_cpu_observations_are_accepted(self) -> None:
        self.verify()

    def test_method_duration_and_accepted_load_are_not_mutable(self) -> None:
        for field, value in (("method", "unknown"), ("version", "7.2.1"),
                             ("sampleIntervalSeconds", 0.1), ("intervalBeforeSeconds", 0.998),
                             ("intervalDuringSeconds", 0), ("intervalBeforeSeconds", float("nan"))):
            with self.subTest(field=field):
                self.setUp()
                for record in (self.rows[0], cast(gate.JsonObject, self.rows[0]["attemptRecord"])):
                    cast(gate.JsonObject, record["hostLoad"])[field] = value
                with self.assertRaises(ValueError):
                    self.verify()

    def test_mixed_or_forged_record_and_unknown_source_are_rejected(self) -> None:
        del self.rows[0]["hostLoad"]
        with self.assertRaises(ValueError):
            self.verify()
        self.records[host.PRODUCER] = ("unknown", 1)
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            self.verify()

    def test_accepted_worker_above_quiet_limit_is_rejected(self) -> None:
        for record in (self.rows[0], cast(gate.JsonObject, self.rows[0]["attemptRecord"])):
            record["loadRatioAfter"] = 0.5
            cast(gate.JsonObject, record["hostLoad"])["cpuTimesDuring"] = cpu_times(50.0, 50.0)
        with self.assertRaisesRegex(ValueError, "exceeds limit"):
            self.verify()

    def test_short_worker_interval_is_rejected(self) -> None:
        for record in (self.rows[0], cast(gate.JsonObject, self.rows[0]["attemptRecord"])):
            cast(gate.JsonObject, record["hostLoad"])["intervalDuringSeconds"] = 0.999
        with self.assertRaisesRegex(ValueError, "interval"):
            self.verify()

    def test_cpu_times_must_be_observed_valid_and_match_ratio(self) -> None:
        invalid = (cpu_times(0.0, 0.0), {"user": 10.0, "system": 0.0},
                   {"user": -1.0, "system": 0.0, "idle": 90.0},
                   {"user": float("nan"), "system": 0.0, "idle": 90.0},
                   {"user": 10.0, "system": 0.0, "idle": 90.0, "unknown": 1.0},
                   cpu_times(30.0, 70.0))
        for times in invalid:
            with self.subTest(times=times):
                self.setUp()
                for record in (self.rows[0], cast(gate.JsonObject, self.rows[0]["attemptRecord"])):
                    cast(gate.JsonObject, record["hostLoad"])["cpuTimesBefore"] = times
                with self.assertRaises(ValueError):
                    self.verify()

    def test_accepted_worker_rejects_changed_argv_or_stdout(self) -> None:
        for record in (self.rows[0], cast(gate.JsonObject, self.rows[0]["attemptRecord"])):
            cast(list[object], cast(gate.JsonObject, record["lifecycle"])["argv"])[3] = "/other-fixture"
        with self.assertRaisesRegex(ValueError, "lifecycle/argv"):
            self.verify()
        self.setUp()
        (self.raw_root / "0/stdout.raw").write_text('{"sample": 1}', encoding="utf8")
        with self.assertRaisesRegex(ValueError, "stdout differs"):
            self.verify()

    def test_load_rejected_retry_can_be_followed_by_accepted_sample(self) -> None:
        first = worker(0, self.raw_root)
        first.update({"accepted": False, "reason": "host load exceeded limit", "loadRatioAfter": 0.3})
        cast(gate.JsonObject, first["hostLoad"])["cpuTimesDuring"] = cpu_times(30.0, 70.0)
        self._use_retry_attempts(first)
        self.verify()

    def test_unobserved_worker_retries_only_with_actual_zero_counters(self) -> None:
        first = worker(0, self.raw_root)
        first.update({"accepted": False, "reason": "host load observation unavailable",
                      "hostLoadErrorType": "NoObservation", "loadRatioAfter": None})
        cast(gate.JsonObject, first["hostLoad"])["cpuTimesDuring"] = cpu_times(0.0, 0.0)
        self._use_retry_attempts(first)
        self.verify()
        for record in (first, cast(gate.JsonObject, first["attemptRecord"])):
            cast(gate.JsonObject, record["hostLoad"])["cpuTimesDuring"] = cpu_times(1.0, 0.0)
        with self.assertRaisesRegex(ValueError, "unobserved"):
            self.verify()

    def test_non_load_failed_attempts_cannot_be_retried_as_success(self) -> None:
        for reason in ("worker command raised", "host load observation failed"):
            with self.subTest(reason=reason):
                first = worker(0, self.raw_root)
                first.update({"accepted": False, "reason": reason, "errorType": "TimeoutError",
                              "actualExit": None, "workerStarted": None, "lifecycle": None,
                              "loadRatioAfter": None})
                if reason == "host load observation failed":
                    first["workerStarted"] = True
                cast(gate.JsonObject, first["hostLoad"])["intervalDuringSeconds"] = None
                self._use_retry_attempts(first)
                with self.assertRaises(ValueError):
                    self.verify()

    def test_missing_duration_cannot_be_accepted(self) -> None:
        for record in (self.rows[0], cast(gate.JsonObject, self.rows[0]["attemptRecord"])):
            record["loadRatioAfter"] = None
            cast(gate.JsonObject, record["hostLoad"])["intervalDuringSeconds"] = None
        with self.assertRaises(ValueError):
            self.verify()

    def test_old_producer_cannot_claim_new_method(self) -> None:
        self.records[host.PRODUCER] = (next(iter(host.LEGACY_PRODUCER_SHA256)), 1)
        with self.assertRaisesRegex(ValueError, "mixed"):
            self.verify()
