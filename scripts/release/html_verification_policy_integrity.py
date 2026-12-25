from __future__ import annotations

from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture
from html_verification_mutations import (
    _set_policy_test_field,
    add_cold_open_tail,
    remove_full_y_phase,
    violate_quiet_load,
)
from html_verification_objects import json_object, json_object_at


class PolicyIntegrityTest(MeasurementFixture):
    def test_p95_only_regression_is_rejected(self) -> None:
        path = self.bundle / "0/reports/candidate-4.json"
        self.mutate_report(path, add_cold_open_tail)
        self.reaggregate(0)
        result = gate.read_json(self.result_paths[0])
        delta = result["policy"]["aggregate"]["comparison"]["cold_open"]
        self.assertEqual(delta["elapsed_ms_delta_median"], 0)
        self.assertGreater(delta["elapsed_ms_delta_p95"], 0)
        gate._verify_legacy_diagnostic(self.bundle, self.root)

    def test_false_policy_flag_fails(self) -> None:
        self.mutate_json(
            self.result_paths[0],
            lambda value: json_object_at(value, "policy").update(policyPass=False),
        )
        self.reject()

    def test_policy_version_fails_when_corrupted(self) -> None:
        self.mutate_json(
            self.result_paths[0],
            lambda value: json_object_at(value, "policy").update(version="wrong"),
        )
        self.reject()

    def test_policy_method_fails_when_corrupted(self) -> None:
        self.mutate_json(
            self.result_paths[0],
            lambda value: _set_policy_test_field(value, "method", "wrong"),
        )
        self.reject()

    def test_policy_family_alpha_fails_when_corrupted(self) -> None:
        self.mutate_json(
            self.result_paths[0],
            lambda value: json_object_at(value, "policy").update(comparisonAlpha=0.05),
        )
        self.reject()

    def test_policy_p_value_fails_when_corrupted(self) -> None:
        self.mutate_json(
            self.result_paths[0],
            lambda value: _set_policy_test_field(value, "pValue", 0.0),
        )
        self.reject()

    def test_missing_phase_fails(self) -> None:
        self.mutate_report(
            self.report_paths[0][0],
            remove_full_y_phase,
        )
        self.reject()

    def test_same_session_resize_requires_new_raster_frame(self) -> None:
        self.mutate_report(
            self.report_paths[0][0],
            lambda value: json_object_at(
                value, "samples", 0, "phases", "same_session_resize", "resize_evidence"
            ).update(real_raster_frame=False),
        )
        self.reject()

    def test_same_session_resize_rejects_one_pixel_width_change(self) -> None:
        def mutate(value: JsonObject) -> None:
            resize = json_object_at(value, "samples", 0, "phases", "same_session_resize")
            evidence = json_object(resize["resize_evidence"])
            evidence["to_viewport"] = {"width": 1281, "height": 900, "scale": 1}
            measurement = json_object(resize["measurement"])
            json_object(measurement["frame"]).update(
                viewport=evidence["to_viewport"], pixel_bytes=1281 * 900 * 4
            )

        self.mutate_report(self.report_paths[0][0], mutate)
        self.reject()

    def test_worker_viewport_mismatch_and_partial_full_y_fail(self) -> None:
        path = self.report_paths[0][0]
        self.mutate_report(
            path,
            lambda value: json_object_at(value, "samples", 0).update(
                viewport={"width": 620, "height": 900, "scale": 1}
            ),
        )
        with self.assertRaisesRegex(ValueError, "worker viewport differs"):
            gate._verify_legacy_diagnostic(self.bundle, self.root)
        self.mutate_report(
            path,
            lambda value: json_object_at(value, "samples", 0).update(
                viewport={"width": 1280, "height": 900, "scale": 1}
            ),
        )
        candidate_path = next(
            report_path for report_path in self.report_paths[0]
            if report_path.name.startswith("candidate")
        )
        self.mutate_report(
            candidate_path,
            lambda value: json_object_at(value, "samples", 0, "phases", "full_y").update(
                actual_bottom=False
            ),
        )
        with self.assertRaisesRegex(ValueError, "full-Y span incomplete"):
            gate._verify_legacy_diagnostic(self.bundle, self.root)

    def test_quiet_load_violation_fails(self) -> None:
        self.mutate_json(self.manifest_paths[0], violate_quiet_load)
        with self.assertRaisesRegex(ValueError, "worker quiet load limit exceeded"):
            gate._verify_legacy_diagnostic(self.bundle, self.root)

    def test_duplicate_json_key_and_transport_traversal_fail(self) -> None:
        (self.bundle / "bundle.json").write_text('{"schema":"a","schema":"b"}')
        self.reject()
        json_object_at(self.transport, "files", 0)["relativePath"] = "../outside.json"
        self.save_transport()
        self.reject()
