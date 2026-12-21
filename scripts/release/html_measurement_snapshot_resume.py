from __future__ import annotations

import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch_resume import ResumeFixture


class SnapshotResumeTest(ResumeFixture):
    def test_resume_snapshot_uses_declared_role_with_same_basename(self) -> None:
        for same_digest in (False, True):
            with self.subTest(same_digest=same_digest):
                directory = self.root / str(same_digest)
                old = producer.write(directory / "candidate/shared-source-snapshot.json", {"records": []})
                other = producer.write(directory / "parent/shared-source-snapshot.json",
                                       {"records": [] if same_digest else [1]})
                current = producer.write(directory / "new/shared-source-snapshot.json", {"records": []})
                artifact = producer.write(directory / "candidate/build-artifact.json",
                                          {"sourceSnapshotRef": old})
                bundle, receipt = self.resume_context_fixture(
                    directory, [{**other, "exists": True}, {**old, "exists": True}],
                    [old, other, artifact],
                )
                receipt["buildArtifacts"] = {"candidate": artifact}
                role = producer._resume_candidate_snapshot_pin(bundle, receipt)
                self.assertEqual(producer._resume_context_pin(bundle, receipt, current, role), old)

    def test_resume_context_rejects_missing_or_duplicate_declared_row(self) -> None:
        for rows in (0, 2):
            with self.subTest(rows=rows):
                directory = self.root / str(rows)
                old = producer.write(directory / "old/shared-source-snapshot.json", {"records": []})
                current = producer.write(directory / "new/shared-source-snapshot.json", {"records": []})
                bundle, receipt = self.resume_context_fixture(
                    directory, [{**old, "exists": True}] * rows, [old],
                )
                with self.assertRaisesRegex(ValueError, "ambiguous or missing"):
                    producer._resume_context_pin(bundle, receipt, current, old)

    def test_resume_context_rejects_missing_or_mismatched_row_identity(self) -> None:
        for case in ("missing", "sha"):
            with self.subTest(case=case):
                directory = self.root / case
                old = producer.write(directory / "old/shared-source-snapshot.json", {"records": []})
                current = producer.write(directory / "new/shared-source-snapshot.json", {"records": []})
                row = {**old, "exists": True}
                if case == "missing":
                    row["exists"] = False
                else:
                    row["sha256"] = "0" * 64
                bundle, receipt = self.resume_context_fixture(directory, [row], [old])
                with self.assertRaisesRegex(ValueError, "resume context input differs"):
                    producer._resume_context_pin(bundle, receipt, current, old)

    def test_resume_rejects_missing_role_declarations_and_conflicting_catalog_pins(self) -> None:
        directory = self.root / "roles"
        first = producer.write(directory / "first.json", {"value": 1})
        second = producer.write(directory / "second.json", {"value": 2})
        missing = producer.write(directory / "missing.json", {})
        expected_a = producer.write(directory / "expected-a.json", {"catalogCaptureValidationRef": first})
        expected_b = producer.write(directory / "expected-b.json", {"catalogCaptureValidationRef": second})
        bundle_path = directory / "bundle"
        producer.write_transport_bundle(bundle_path, "a" * 40,
                                        [first, second, missing, expected_a, expected_b], [])
        bundle = gate.Bundle(bundle_path)
        with self.assertRaises((ValueError, TypeError)):
            producer._resume_candidate_snapshot_pin(bundle, {"buildArtifacts": {"candidate": missing}})
        for attempts in ([], [{"expected": missing}],
                         [{"expected": expected_a}, {"expected": expected_b}]):
            with self.subTest(attempts=len(attempts)), self.assertRaises((ValueError, TypeError)):
                producer._resume_catalog_validation_pin(bundle, {"attempts": attempts})
