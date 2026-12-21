from __future__ import annotations

import hashlib
import json
from unittest.mock import patch

import html_performance_fresh_reference as fresh_reference
import html_performance_owner_lock
import html_performance_reference as reference_domain
import html_performance_remote_admission as remote_admission
import html_performance_remote_evidence as remote_evidence
from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture


class RemoteBuildTest(MeasurementFixture):
    def test_remote_candidate_requires_the_admitted_owner_and_snapshot_lock(self) -> None:
        expected = gate.read_json(self.expected_paths[0])
        pair = gate._object(expected["sourcePair"], "source pair")
        lock = (self.root / gate.HARNESS_ROOT / "Cargo.lock").read_bytes()
        owner_sha = hashlib.sha256(lock).hexdigest()
        path = gate.HARNESS_ROOT + "Cargo.lock"
        for index, (proof_sha, snapshot_sha, error) in enumerate((
            (owner_sha, owner_sha, "remote tool launcher"),
            ("f" * 64, "f" * 64, "unapproved owner harness lock"),
            (owner_sha, "f" * 64, "remote candidate source snapshot differs"),
        )):
            with self.subTest(proof_lock=proof_sha, snapshot_lock=snapshot_sha):
                source = gate.Bundle(self.bundle).json(pair["before"])
                records = gate.current_source(self.root, source)
                snapshot_records = {**records, path: (snapshot_sha, len(lock))}
                rows = [{"path": name, "sha256": checksum, "size": size}
                        for name, (checksum, size) in snapshot_records.items()]
                snapshot = self.add_file(f"/remote/owner/snapshot-{index}", f"remote/owner/snapshot-{index}", {
                    "records": rows, "digest": hashlib.sha256(json.dumps(
                        rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                })
                ref = self.add_file(f"/remote/owner/build-{index}", f"remote/owner/build-{index}", {
                    "schema": "krr-html-performance-build-artifact-v3", "arm": "candidate", "buildExit": 0,
                    "lockSha256": proof_sha, "sourceBeforeRef": pair["before"], "sourceSnapshotRef": snapshot,
                })
                self.save_transport()
                with (patch.object(remote_evidence, "LOCK_SHA", "0" * 64),
                      patch.object(html_performance_owner_lock, "admit_owner_harness_lock",
                                   return_value=(lock, owner_sha)) as admit,
                      self.assertRaisesRegex(ValueError, error)):
                    remote_evidence.validate_remote_candidate_build(gate.Bundle(self.bundle), self.root, ref, self.head)
                admit.assert_called_once_with(self.root)

    def test_fresh_reference_source_proof_inputs_are_bound_to_measurement_context(self) -> None:
        fields = ("controllerSourceBeforeRef", "selectedSourceProofRef", "sourceBeforeRef", "sourceSnapshotRef")
        pins = [self.add_file(f"/fresh/{field}.json", f"fresh/{field}.json", {"field": field}) for field in fields]
        source_pins: JsonObject = dict(zip(fields, pins, strict=True))
        proof: JsonObject = {**source_pins, "referenceRole": "fresh-history-source"}
        context = self.add_file("/fresh/context.json", "fresh/context.json", {
            "inputs": [{**pin, "exists": True} for pin in pins]})
        self.save_transport()
        expected: JsonObject = {"referenceParent": {"sourceRefs": pins},
                                "sourcePair": {"before": pins[0]}, "endpointRefs": {"before": context}}
        bundle = gate.Bundle(self.bundle)
        fresh_reference.require_fresh_source_inputs(bundle, expected, proof)
        for invalid_role in (source_pins, {**source_pins, "referenceRole": "candidate"}):
            with self.assertRaisesRegex(ValueError, "fresh reference build role differs"):
                fresh_reference.require_fresh_source_inputs(bundle, expected, invalid_role)
        wrong = dict(proof)
        wrong["sourceSnapshotRef"] = pins[2]
        with self.assertRaisesRegex(ValueError, "role declarations differ"):
            fresh_reference.require_fresh_source_inputs(bundle, expected, wrong)
        expected["sourcePair"] = {"before": pins[1]}
        with self.assertRaisesRegex(ValueError, "controller source differs"):
            fresh_reference.require_fresh_source_inputs(bundle, expected, proof)

    def test_remote_baseline_cannot_switch_to_sdk_or_unselected_history(self) -> None:
        selection = reference_domain.ActiveReference("active", "a" * 40, "b" * 64, "c" * 64, {})
        cases: list[JsonObject] = [{}, {"referenceParent": {"role": "reference-history-other",
                                   "armId": "reference-history-other", "recordId": "other",
                                   "referenceKind": "accepted-history-candidate", "publishedSdk": False,
                                   "originalArm": "candidate"}}]
        with patch.object(reference_domain, "active_reference_at_commit", return_value=selection):
            for expected in cases:
                with self.subTest(expected=expected), \
                     self.assertRaisesRegex(ValueError, "remote baseline is not the active history reference"):
                    remote_evidence.validate_remote_history_baseline(
                        gate.Bundle(self.bundle), self.root, expected, self.head)

    def test_formal_verifier_rejects_untrusted_remote_context(self) -> None:
        with self.assertRaisesRegex(ValueError, "remote evidence context differs"):
            gate._verify(self.bundle, self.root, require_catalog=True, remote_context={})
        with self.assertRaisesRegex(ValueError, "remote evidence context is unauthenticated"):
            remote_admission.RemoteEvidenceContext(self.head, "0" * 64, {}, authority=object())
