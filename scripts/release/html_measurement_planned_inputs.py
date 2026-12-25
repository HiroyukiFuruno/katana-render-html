from __future__ import annotations

from typing import cast

import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class PlannedInputsTest(BatchFixture):
    def test_context_preflight_checks_every_catalog_input_reference(self) -> None:
        keys = ("operationPlanRef", "domStateRef", "operationEvidenceRef", "catalogManifestRef",
                "catalogPlanRef", "catalogCaptureValidationRef", "catalogBinaryProofRef",
                "catalogBuildReportRef", "catalogCaptureBinaryRef", "catalogCurrentBuildReportRef",
                "chromeCaptureRef", "chromeReceiptRef", "fontIdentityRequestRef",
                "fontIdentityResponseRef", "fontIdentityProbeBinary")
        expected: gate.JsonObject = {key: {"path": key, "sha256": key} for key in keys}
        extra: list[gate.JsonObject] = [
            {"path": key, "sha256": key} for key in ("snapshot", "capture", "link", "font")
        ]
        refs = [cast(gate.JsonObject, expected[key]) for key in keys] + extra
        execution: list[gate.JsonObject] = [{"path": name, "sha256": name}
                                            for name in ("binary", "fixture", "lock")]
        refs.extend(execution)
        context: gate.JsonObject = {"inputs": [{**ref, "exists": True} for ref in refs]}
        def validate(value: gate.JsonObject) -> None:
            gate.validate_context_input_refs(value, expected, extra[0], extra[1], [extra[2]], [extra[3]], execution)
        validate(context)
        checked = gate.validate_context_input_refs(context, expected, extra[0], extra[1], [extra[2]], [extra[3]], execution)
        self.assertEqual(checked["binary"]["sha256"], "binary")
        for ref in refs:
            rows = [{**item, "exists": True} for item in refs if item != ref]
            with self.subTest(path=ref["path"]), self.assertRaisesRegex(ValueError, "context is missing"):
                validate({"inputs": rows})
        for change in ({"exists": False}, {"sha256": "different"}):
            rows = [{**ref, "exists": True} for ref in refs]
            rows[0].update(change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "context differs"):
                validate({"inputs": rows})

    def test_planned_input_validation_rejects_later_missing_references(self) -> None:
        snapshot: gate.JsonObject = {"path": "snapshot", "sha256": "snapshot"}
        first: gate.JsonObject = {"operationPlanRef": {"path": "first", "sha256": "first"},
                                  "domStateRef": {"path": "dom", "sha256": "dom"}}
        later: gate.JsonObject = {"operationPlanRef": {"path": "later", "sha256": "later"},
                                  "domStateRef": {"path": "dom", "sha256": "dom"}}
        execution: list[gate.JsonObject] = [{"path": name, "sha256": name}
                                            for name in ("binary", "fixture", "lock")]
        refs = [snapshot, cast(gate.JsonObject, first["operationPlanRef"]),
                cast(gate.JsonObject, first["domStateRef"]),
                cast(gate.JsonObject, later["operationPlanRef"]), *execution]
        plans: list[tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject | None,
                          list[gate.JsonObject], list[gate.JsonObject], list[gate.JsonObject]]] = [
            (expected, snapshot, None, [], [], execution) for expected in (first, later)
        ]
        producer._validate_planned_inputs({"inputs": [{**ref, "exists": True} for ref in refs]}, plans)
        for absent in ("later", "binary", "fixture", "lock"):
            context: gate.JsonObject = {"inputs": [{**ref, "exists": True} for ref in refs
                                                   if ref["path"] != absent]}
            with self.subTest(absent=absent):
                with self.assertRaisesRegex(ValueError, "context is missing"):
                    producer._validate_planned_inputs(context, plans)
