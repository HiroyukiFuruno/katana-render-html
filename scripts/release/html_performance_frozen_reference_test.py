from pathlib import Path
import unittest
from unittest.mock import Mock

import html_performance_frozen_reference as frozen
from html_performance_reference import ActiveReference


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
