import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import html_performance_frozen_projection as projection
import html_performance_frozen_reference as frozen
from html_performance_reference import ActiveReference


class FrozenReferenceEnvironmentTest(unittest.TestCase):
    def setUp(self) -> None:
        self.environment: dict[str, object] = {"platform": "macOS-27.2.1-arm64", "cpuCount": 12,
                                               "rustc": "rustc 1.100.1", "cargo": "cargo 1.100.1"}

    def load_reference(self, version: int, environment: dict[str, object] | None) -> None:
        payload: dict[str, object] = {"schema": f"krr-html-frozen-performance-reference-v{version}",
                                      "originalBundleManifestSha256": "a" * 64,
                                      "conditions": {str(index): {} for index in range(84)}}
        if version == 2:
            payload["measurementEnvironment"] = self.environment
        raw = json.dumps(payload).encode()
        with (patch.object(projection.gate, "_git_output", return_value=raw),
              patch.object(projection, "REFERENCE_SHA256", projection.hashlib.sha256(raw).hexdigest())):
            projection.load_committed_reference(Path("/repo"), "head", measurement_environment=environment)

    def test_legacy_reference_remains_readable_but_cannot_start_new_measurement(self) -> None:
        self.load_reference(1, None)
        with self.assertRaisesRegex(ValueError, "no recorded measurement environment"):
            self.load_reference(1, self.environment)

    def test_environment_matches_before_candidate_measurement(self) -> None:
        self.load_reference(2, self.environment)
        with self.assertRaisesRegex(ValueError, "differs: cargo, platform, rustc"):
            self.load_reference(2, {**self.environment, "platform": "macOS-27.2-arm64",
                                    "rustc": "rustc 1.97.1", "cargo": "cargo 1.97.1"})

    def test_superseded_reference_can_only_authenticate_existing_evidence(self) -> None:
        raw = json.dumps({"schema": "krr-html-frozen-performance-reference-v1",
                          "originalBundleManifestSha256": "b" * 64,
                          "conditions": {str(index): {} for index in range(84)}}).encode()
        digest = projection.hashlib.sha256(raw).hexdigest()
        with (patch.object(projection.gate, "_git_output", return_value=raw),
              patch.object(projection, "REFERENCE_SHA256", "c" * 64),
              patch.object(projection, "HISTORICAL_REFERENCE_SHA256", digest)):
            self.assertEqual(len(projection.load_committed_reference(Path("/repo"), "historical")), 84)
            with self.assertRaisesRegex(ValueError, "require the current fixed reference"):
                projection.load_committed_reference(Path("/repo"), "historical",
                                                    measurement_environment=self.environment)


class FrozenReferenceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.binary_hash = "a" * 64
        self.plan_hash = "b" * 64
        self.artifact = {"path": "/root/build.json", "sha256": "c" * 64}
        arm = {"binary_sha256": self.binary_hash, "source_snapshot_sha256": "d" * 64,
               "lock_sha256": "e" * 64, "build_artifact_ref": self.artifact}
        self.reference = ActiveReference("reference", "f" * 40, "1" * 64, "2" * 64, {
            "binarySha256": self.binary_hash, "sourceSnapshotSha256": "d" * 64,
            "lockSha256": "e" * 64, "buildArtifactSha256": self.artifact["sha256"],
        })
        reports = [
            (role, {"path": f"/root/{role}-{pair}.json"})
            for pair in range(5) for role in ("baseline", "candidate")
        ]
        self.expected = {"catalogCondition": {"condition_id": "fixture/operation/620x900@1"},
                         "arms": {"candidate": arm}, "operation_plan_sha256": self.plan_hash,
                         "operationPlanRef": {"path": "/root/plan.json", "sha256": self.plan_hash},
                         "reportPins": [pin for _, pin in reports]}
        self.plan = {"profile": "catalog-plan84", "conditionId": "fixture/operation/620x900@1",
                     "caseId": "fixture", "state": "operation", "operationKind": "click",
                     "targetSelector": "#target", "fixtureSha256": "a" * 64,
                     "viewport": {"width": 620, "height": 900, "scale": 1},
                     "operationStream": [{"type": "click"}], "operationEvidencePath": "/old/evidence"}
        self.attempt = {"expected": "expected", "pairManifest": "pairs"}
        self.bundle = Mock()
        envelopes = {
            "expected": self.expected, "pairs": {"order": [{"arm": role} for role, _ in reports]},
            "/root/plan.json": self.plan,
        }
        self.bundle.json.side_effect = lambda pin: envelopes[pin["path"] if isinstance(pin, dict) else pin]
        self.bundle.file.side_effect = lambda pin: Path(pin["path"])

    def test_uses_the_original_candidate_arm_as_the_fixed_reference(self) -> None:
        identity, condition = frozen._condition(self.bundle, self.attempt, self.reference)
        self.assertEqual(identity, "fixture/operation/620x900@1")
        self.assertEqual(condition.operation_plan_sha256, self.plan_hash)
        self.assertEqual(condition.sample_reports, tuple(Path(f"/root/candidate-{pair}.json") for pair in range(5)))

    def test_rejects_a_different_candidate_build(self) -> None:
        self.expected["arms"]["candidate"]["binary_sha256"] = "3" * 64
        with self.assertRaisesRegex(ValueError, "frozen reference candidate build differs"):
            frozen._condition(self.bundle, self.attempt, self.reference)

    def test_rejects_duplicate_reference_reports(self) -> None:
        self.expected["reportPins"][3] = self.expected["reportPins"][1]
        with self.assertRaisesRegex(ValueError, "five frozen reference reports required"):
            frozen._condition(self.bundle, self.attempt, self.reference)

    def test_compares_the_operation_without_using_run_specific_receipt_paths(self) -> None:
        original = frozen.operation_identity(self.plan)
        relocated = {**self.plan, "operationEvidencePath": "/new/evidence"}
        self.assertEqual(frozen.operation_identity(relocated), original)
        altered = {**relocated, "operationStream": [{"type": "resize"}]}
        self.assertNotEqual(frozen.operation_identity(altered), original)

    def test_input_state_click_coordinates_follow_the_same_target(self) -> None:
        def plan(clicked_x: float, selector: str = "#accordion") -> dict[str, object]:
            return {**self.plan, "operationKind": "input-state-expanded", "targetSelector": selector,
                    "operationStream": [
                        {"kind": "pointer_move", "x": clicked_x, "y": 100},
                        {"kind": "pointer_down", "x": clicked_x, "y": 100, "button": 0},
                        {"kind": "pointer_up", "x": clicked_x, "y": 100, "button": 0},
                    ]}

        original = frozen.operation_identity(plan(310.0))
        self.assertEqual(frozen.operation_identity(plan(65.0)), original)
        self.assertNotEqual(frozen.operation_identity(plan(65.0, "#other")), original)
