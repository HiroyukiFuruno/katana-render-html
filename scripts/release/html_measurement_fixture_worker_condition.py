from __future__ import annotations

import subprocess
from pathlib import Path

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_worker import WorkerFixture


class ConditionFixture(WorkerFixture):
    def _condition_case(
        self,
    ) -> tuple[typed_producer.ArmBuildResult, Path, typed_producer.FilePin,
               dict[str, typed_producer.ArmPin], typed_producer.ExpectedPerformance,
               gate.JsonObject]:
        candidate_binary = self.root / "candidate-worker"
        candidate_binary.write_bytes(b"candidate worker")
        candidate_build = typed_producer.ArmBuildResult(
            [], candidate_binary, gate.sha256(candidate_binary),
            {"lockSha256": gate.LOCK_SHA}, [])
        snapshot: typed_producer.FilePin = {
            "path": str(self.plan), "sha256": gate.sha256(self.plan)}
        artifact: typed_producer.FilePin = {
            "path": str(self.plan), "sha256": gate.sha256(self.plan)}
        arms: dict[str, typed_producer.ArmPin] = {
            "baseline-0.4.23": {
                "binary_sha256": self.build.binary_sha256,
                "source_snapshot_sha256": snapshot["sha256"],
                "lock_sha256": gate.LOCK_SHA, "build_artifact_ref": artifact,
            },
            "candidate": {
                "binary_sha256": candidate_build.binary_sha256,
                "source_snapshot_sha256": snapshot["sha256"],
                "lock_sha256": gate.LOCK_SHA, "build_artifact_ref": artifact,
            },
        }
        expected: typed_producer.ExpectedPerformance = {
            "fixture_sha256": gate.sha256(self.fixture),
            "operation_plan_sha256": gate.sha256(self.plan),
            "operation": "test", "expected_dom_state_sha256": gate.sha256(self.plan),
            "viewport": self.viewport,
            "provenance": {"rustc": "rustc", "cargo": "cargo",
                            "environment_sha256": "e" * 64},
            "arms": arms, "reportPins": [], "operationPlanRef": artifact,
            "domStateRef": artifact,
        }
        return (candidate_build, candidate_binary, snapshot, arms, expected,
                {"catalog": False})

    def _worker_report_sample(
        self, expected: typed_producer.ExpectedPerformance,
    ) -> gate.JsonObject:
        phases: gate.JsonObject = {}
        frame = {"viewport": self.viewport, "pixel_bytes": 800 * 600 * 4,
                 "scroll_y": 100.0}
        for phase in gate.PHASES:
            measurement = {"elapsed_ms": 1.0, "peak_rss_bytes": 100, "frame": frame.copy()}
            phases[phase] = ({"measurement": measurement}
                             if phase in ("post_operation", "same_session_resize")
                             else measurement)
        full_y = gate._object(phases["full_y"], "full-Y sample")
        full_y.update({"max_frame_elapsed_ms": 1.0, "scroll_steps": 1,
                       "max_scroll": 100.0, "final_scroll_y": 100.0,
                       "actual_bottom": True})
        post = gate._object(phases["post_operation"], "post-operation sample")
        post.update({"operation": expected["operation"],
                     "expected_dom_state_sha256": expected["expected_dom_state_sha256"]})
        resize = gate._object(phases["same_session_resize"], "resize sample")
        resize["resize_evidence"] = {
            "from_viewport": self.viewport,
            "to_viewport": {"width": 600, "height": 600, "scale": 1},
            "generation_before": 0, "generation_after": 1, "real_raster_frame": True,
        }
        return {"phases": phases}

    def _known_navigation_collection_case(self) -> tuple[
        typed_producer.ArmBuildResult, Path, typed_producer.FilePin,
        dict[str, typed_producer.ArmPin], typed_producer.ExpectedPerformance,
        gate.JsonObject, list[gate.JsonObject], subprocess.CalledProcessError,
    ]:
        candidate, binary, snapshot, arms, expected, row = self._condition_case()
        failures, error, known = self._known_navigation_failure()
        expected["referenceParent"] = known["referenceParent"]
        expected["catalogCondition"] = {
            **gate._object(known["catalogCondition"], "known catalog condition"),
            "case_id": "navigation", "state": "top",
        }
        expected["operationEvidenceRef"] = snapshot
        row.update({"catalog": True, "condition_id": "navigation/top/1280x900@1",
                    "case_id": "navigation", "state": "top",
                    "operation_kind": "navigation-pointer-click",
                    "operation_evidence": snapshot})
        baseline_id = gate.baseline_arm_id(expected)
        arms[baseline_id] = arms.pop("baseline-0.4.23")
        expected["arms"] = arms
        return candidate, binary, snapshot, arms, expected, row, failures, error

    def _collect_condition(
        self, *, folder: Path, candidate: typed_producer.ArmBuildResult,
        candidate_binary: Path, snapshot: typed_producer.FilePin,
        arms: dict[str, typed_producer.ArmPin],
        expected: typed_producer.ExpectedPerformance, row: gate.JsonObject,
        batch_deadline: float | None = None,
    ) -> typed_producer.ConditionWorkerCollection:
        return producer._collect_condition_worker_pairs(
            folder=folder, row=row, expected=expected, fixture=self.fixture,
            plan_path=self.plan, width=800, height=600, viewport=self.viewport,
            builds={"baseline": self.build, "candidate": candidate},
            binaries={"baseline": self.binary, "candidate": candidate_binary},
            arms=arms, root=self.root, lifecycle=self.logs, lock=self.plan,
            snapshot=snapshot, environment_sha="e" * 64, batch_deadline=batch_deadline,
        )

    def _assert_collection_raises(
        self, error_type: type[BaseException], *, folder: Path,
        candidate: typed_producer.ArmBuildResult, candidate_binary: Path,
        snapshot: typed_producer.FilePin, arms: dict[str, typed_producer.ArmPin],
        expected: typed_producer.ExpectedPerformance, row: gate.JsonObject,
        batch_deadline: float | None = None,
    ) -> None:
        with self.assertRaises(error_type):
            self._collect_condition(
                folder=folder, candidate=candidate, candidate_binary=candidate_binary,
                snapshot=snapshot, arms=arms, expected=expected, row=row,
                batch_deadline=batch_deadline,
            )
