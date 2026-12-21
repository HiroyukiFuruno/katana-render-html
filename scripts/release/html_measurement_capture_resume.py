from __future__ import annotations

from pathlib import Path

import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch_resume import ResumeFixture


class CaptureResumeTest(ResumeFixture):
    def test_resume_reuses_context_capture_validation_across_output_directories(self) -> None:
        name = "catalog-chrome-capture-validation.json"
        old = producer.write(self.root / "old" / name, {"status": "passed"})
        new = producer.write(self.root / "new" / name, {"status": "passed"})
        expected = producer.write(self.root / "old/expected.json", {
            "catalogCaptureValidationRef": old,
        })
        bundle, receipt = self.resume_context_fixture(
            self.root / "old", [{**old, "exists": True}], [old, expected],
        )
        receipt["attempts"] = [{"expected": expected}]
        role = producer._resume_catalog_validation_pin(bundle, receipt)
        self.assertEqual(producer._resume_context_pin(bundle, receipt, new, role), old)

    def test_empty_resume_finds_capture_validation_in_original_context(self) -> None:
        name = "catalog-chrome-capture-validation.json"
        old = producer.write(self.root / "old" / name, {"status": "passed"})
        new = producer.write(self.root / "new" / name, {"status": "passed"})
        bundle, receipt = self.resume_context_fixture(
            self.root / "old", [{**old, "exists": True}], [old],
        )
        receipt["attempts"] = []
        role = producer._resume_catalog_validation_pin(bundle, receipt, Path(old["path"]))
        self.assertEqual(producer._resume_context_pin(bundle, receipt, new, role), old)
        changed = producer.write(self.root / "new" / name, {"status": "changed"})
        with self.assertRaisesRegex(ValueError, "resume context input differs"):
            producer._resume_context_pin(bundle, receipt, changed, role)

    def test_empty_resume_preserves_catalog_role_across_two_closed_batches(self) -> None:
        name = "catalog-chrome-capture-validation.json"
        original = producer.write(self.root / "fresh" / name, {"status": "passed"})
        rows: list[gate.JsonObject] = [{**original, "exists": True}]
        bundle, receipt = self.closed_plan_batch(self.root / "fresh", rows, [original])
        for batch in ("resume-one", "resume-two"):
            previous = Path(gate._text(gate._object(receipt["bundle"], "bundle")["path"], "path")).parent.parent
            role = producer._resume_catalog_validation_pin(bundle, receipt, previous / name)
            current = producer.write(self.root / batch / name, {"status": "passed"})
            selected = producer._resume_context_pin(bundle, receipt, current, role)
            self.assertEqual(selected, original)
            bundle, receipt = self.closed_plan_batch(self.root / batch, rows, [original], selected)
        self.assertEqual(producer._resume_catalog_validation_pin(bundle, receipt), original)
        receipt["catalogCaptureValidationRef"] = {**original, "sha256": "0" * 64}
        with self.assertRaises(ValueError):
            producer._resume_catalog_validation_pin(bundle, receipt)
