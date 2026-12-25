from __future__ import annotations

import copy
import json
import math

from html_verification_baseline_fixture import BaselineFixture
from html_verification_context import JsonObject, gate
from html_verification_objects import json_array_at, json_object, json_object_at


class MeasurementSamplesTest(BaselineFixture):
    def test_measurement_sample_checks_each_frame_and_candidate_operation(self) -> None:
        expected = gate.read_json(self.expected_paths[0])
        plan = gate.read_json(self.bundle / "common/plan.json")
        path = next(path for path in self.report_paths[0] if path.name == "candidate-0.json")
        report = gate.read_json(path)
        sample = gate._objects(report["samples"], "samples")[0]
        gate.validate_measurement_sample(sample, expected, plan, candidate=True)
        invalid_frame = copy.deepcopy(sample)
        phases = gate._object(invalid_frame["phases"], "phases")
        cold = gate._object(phases["cold_open"], "cold")
        gate._object(cold["frame"], "frame")["pixel_bytes"] = 0
        with self.assertRaisesRegex(ValueError, "actual rendered viewport differs"):
            gate.validate_measurement_sample(invalid_frame, expected, plan, candidate=True)
        invalid_operation = copy.deepcopy(sample)
        operation = gate._object(gate._object(invalid_operation["phases"], "phases")
                                 ["post_operation"], "operation")
        operation["visual_change_observed"] = False
        with self.assertRaisesRegex(ValueError, "operation did not produce a changed frame"):
            gate.validate_measurement_sample(invalid_operation, expected, plan, candidate=True)
        gate.validate_measurement_sample(invalid_operation, expected, plan, candidate=False)

    def test_measurement_sample_rejects_changed_catalog_dispatch(self) -> None:
        _, expected, _, _, _ = self._noncomparable_baseline_fixture("sample-dispatch")
        path = next(path for path in self.report_paths[0] if path.name == "candidate-0.json")
        sample = gate._objects(gate.read_json(path)["samples"], "samples")[0]
        catalog = gate._object(expected["catalogCondition"], "catalog")
        reference = gate._object(expected["operationEvidenceRef"], "operation evidence")
        operation = gate._object(gate._object(sample["phases"], "phases")
                                 ["post_operation"], "operation")
        operation["catalog_operation"] = {
            "condition_id": catalog["condition_id"], "case_id": catalog["case_id"],
            "state": catalog["state"], "operation_kind": catalog["operation_kind"],
            "operation_evidence_sha256": reference["sha256"],
            "dispatched_inputs": ["pointer_down"],
        }
        plan: JsonObject = {"operationStream": [{"kind": "pointer_down"}]}
        gate.validate_measurement_sample(sample, expected, plan, candidate=True)
        gate._object(operation["catalog_operation"], "catalog operation")["dispatched_inputs"] = []
        with self.assertRaisesRegex(ValueError, "catalog dispatched inputs differ"):
            gate.validate_measurement_sample(sample, expected, plan, candidate=True)

    def test_candidate_display_phases_require_each_frame_under_three_seconds(self) -> None:
        candidate = next(path for path in self.report_paths[0] if path.name.startswith("candidate"))
        report = json_object(gate.read_json(candidate))
        expected = json_object(gate.read_json(self.expected_paths[0]))
        for phase in gate.DISPLAY_COMPLETION_PHASES:
            for sample in json_array_at(report, "samples"):
                measured = json_object_at(sample, "phases", phase)
                if phase in ("post_operation", "same_session_resize"):
                    measured = json_object(measured["measurement"])
                measured["elapsed_ms"] = 2999.999
            gate._validate_report(report, expected)
            measured = json_object_at(report, "samples", 0, "phases", phase)
            if phase in ("post_operation", "same_session_resize"):
                measured = json_object(measured["measurement"])
            measured["elapsed_ms"] = 3000
            with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, "under 3000 ms"):
                gate._validate_report(report, expected)
            measured["elapsed_ms"] = 2999.999

    def test_candidate_full_y_max_frame_time_is_finite_nonnegative_and_under_three_seconds(self) -> None:
        candidate = next(path for path in self.report_paths[0] if path.name.startswith("candidate"))
        report = json_object(gate.read_json(candidate))
        expected = json_object(gate.read_json(self.expected_paths[0]))
        samples = json_array_at(report, "samples")
        for sample in samples:
            json_object_at(sample, "phases", "full_y")["max_frame_elapsed_ms"] = 2999.999
        gate._validate_report(report, expected)
        measured = json_object_at(report, "samples", 0, "phases", "full_y")
        measured["max_frame_elapsed_ms"] = 0
        gate._validate_report(report, expected)
        for elapsed in (3000, -1, math.nan, math.inf, True, None):
            measured["max_frame_elapsed_ms"] = elapsed
            with self.subTest(elapsed=elapsed), self.assertRaises(ValueError):
                gate._validate_report(report, expected)
        measured.pop("max_frame_elapsed_ms")
        with self.assertRaisesRegex(ValueError, "must be numeric"):
            gate._validate_report(report, expected)

    def test_candidate_full_y_requires_the_captured_bottom_frame_position(self) -> None:
        candidate = next(path for path in self.report_paths[0] if path.name.startswith("candidate"))
        expected = json_object(gate.read_json(self.expected_paths[0]))
        original = json_object(gate.read_json(candidate))
        gate._validate_report(original, expected)

        for invalid in ("missing", math.nan, 999):
            report = json.loads(json.dumps(original))
            frame = json_object_at(report, "samples", 0, "phases", "full_y", "frame")
            if invalid == "missing":
                frame.pop("scroll_y")
            else:
                frame["scroll_y"] = invalid
            with self.subTest(frame_scroll=invalid), self.assertRaises(ValueError):
                gate._validate_report(report, expected)

        # The legacy baseline has no candidate bottom-frame acceptance contract.
        baseline = next(path for path in self.report_paths[0] if path.name.startswith("baseline"))
        baseline_report = json_object(gate.read_json(baseline))
        json_object_at(
            baseline_report, "samples", 0, "phases", "full_y", "frame"
        ).pop("scroll_y")
        gate._validate_report(baseline_report, expected)
