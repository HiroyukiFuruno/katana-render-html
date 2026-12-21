from __future__ import annotations

import hashlib
import json
from unittest.mock import patch

import html_performance_reference as reference_domain
import html_performance_remote_evidence as remote_evidence
import verify_html_performance_evidence as canonical_gate
from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import json_object


class HistoricalRuntimeTest(MeasurementFixture):
    def test_historical_execution_binary_uses_authenticated_original_transport(self) -> None:
        logical = "/captured/original-binary"
        transported = "/captured/old-bundle/payload/binary"
        original = self.add_file(logical, "history/original", b"binary")
        self.add_file(transported, "history/transported", b"binary")
        candidate = self.add_file("/captured/candidate", "history/candidate", b"candidate")
        manifest = self.add_file("/captured/old-bundle/bundle.json", "history/bundle.json", {
            "schema": "krr-html-performance-release-bundle-v1", "head": self.head,
            "files": [{"originalPath": logical, "relativePath": "payload/binary", "sha256": original["sha256"]}],
        })
        wrapper = self.add_file("/captured/wrapper", "history/wrapper", {
            "frozenBinary": original, "sourceBundleManifest": manifest})
        candidate_build = self.add_file("/captured/candidate-build", "history/candidate-build",
                                        {"frozenBinary": candidate})
        self.save_transport()
        role = "reference-history-record"
        expected: JsonObject = {"referenceParent": {"role": role, "armId": role, "recordId": "record",
            "referenceKind": "accepted-history-candidate", "originalArm": "candidate", "publishedSdk": False,
            "wrapperRef": wrapper}, "arms": {role: {"build_artifact_ref": wrapper, "binary_sha256": original["sha256"]},
                "candidate": {"build_artifact_ref": candidate_build}}}
        validated: dict[str, JsonObject] = {"baseline": {"head": self.head, "binarySha256": original["sha256"],
                                                        "buildArtifactSha256": wrapper["sha256"]}}
        bundle = gate.Bundle(self.bundle)
        binaries = gate.execution_binary_refs(bundle, expected, validated)
        self.assertEqual(binaries, {"baseline": {"path": transported, "sha256": original["sha256"]},
                                    "candidate": candidate})
        gate.require_execution_binary_role({"executable": transported, "executable_sha256": original["sha256"]},
                                           binaries["baseline"])
        for role_name, path, sha in (("baseline", logical, original["sha256"]),
                                      ("candidate", transported, candidate["sha256"])):
            with self.subTest(role=role_name), self.assertRaisesRegex(ValueError, "execution binary differs"):
                gate.require_execution_binary_role({"executable": path, "executable_sha256": sha}, binaries[role_name])
        for changed in ({}, {"baseline": {**validated["baseline"], "buildArtifactSha256": "0" * 64}},
                        {"baseline": {**validated["baseline"], "binarySha256": "0" * 64}}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                gate.execution_binary_refs(bundle, expected, changed)
        original_json = bundle.json
        def invalid_mapping(ref: object) -> JsonObject:
            value = json_object(original_json(ref))
            if ref == manifest:
                return {**value, "files": [{"originalPath": logical, "relativePath": "../binary",
                                            "sha256": original["sha256"]}]}
            return value
        with patch.object(bundle, "json", side_effect=invalid_mapping):
            with self.assertRaisesRegex(ValueError, "historical binary transport path differs"):
                gate.execution_binary_refs(bundle, expected, validated)

    def test_remote_candidate_binds_historical_lock_to_selected_git_and_snapshot(self) -> None:
        current_lock = self.root / gate.HARNESS_ROOT / "Cargo.lock"
        old = current_lock.read_bytes() + b"\n# historical fixture\n"
        old_sha = hashlib.sha256(old).hexdigest()
        selection = reference_domain.ActiveReference("active", self.head, "b" * 64, "c" * 64,
                                                     {"lockSha256": old_sha})
        rows = [{"path": gate.HARNESS_ROOT + "Cargo.lock", "sha256": old_sha, "size": len(old)}]
        records = {gate.HARNESS_ROOT + "Cargo.lock": (old_sha, len(old))}
        before = self.add_file("/remote/old-source", "remote/old-source", {"head": self.head, "root": str(self.root)})
        snapshot = self.add_file("/remote/old-snapshot", "remote/old-snapshot", {"records": rows,
            "digest": hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()})
        proof = {"schema": "krr-html-performance-build-artifact-v3", "arm": "candidate", "buildExit": 0,
                 "lockSha256": old_sha, "sourceBeforeRef": before, "sourceSnapshotRef": snapshot}
        ref = self.add_file("/remote/old-build", "remote/old-build", proof)
        self.save_transport()
        bundle = gate.Bundle(self.bundle)
        with patch.object(remote_evidence, "LOCK_SHA", gate.sha256(current_lock)), \
             patch.object(remote_evidence, "_historical_reference_source", return_value=records), \
             patch.object(remote_evidence, "current_source", return_value=records), \
             patch.object(canonical_gate, "git", return_value=old.decode()):
            with self.assertRaisesRegex(ValueError, "remote tool launcher"):
                remote_evidence.validate_remote_candidate_build(bundle, self.root, ref, self.head, historical=selection)
            with self.assertRaisesRegex(ValueError, "remote candidate lock differs"):
                remote_evidence.validate_remote_candidate_build(bundle, self.root, ref, self.head)
            wrong = selection._replace(build_pins={"lockSha256": "0" * 64})
            with self.assertRaisesRegex(ValueError, "historical lock pin differs"):
                remote_evidence.validate_remote_candidate_build(bundle, self.root, ref, self.head, historical=wrong)

    def test_remote_historical_candidate_authenticates_current_owner_lock_separately(self) -> None:
        current_lock = self.root / gate.HARNESS_ROOT / "Cargo.lock"
        controller = current_lock.read_bytes()
        controller_current = controller + b"\n# current owner fixture\n"
        controller_sha = hashlib.sha256(controller_current).hexdigest()
        historical = controller + b"\n# historical fixture\n"
        historical_sha = hashlib.sha256(historical).hexdigest()
        current_lock.write_bytes(controller_current)
        selection = reference_domain.ActiveReference("active", self.head, "b" * 64, "c" * 64,
                                                     {"lockSha256": historical_sha})
        rows = [{"path": gate.HARNESS_ROOT + "Cargo.lock", "sha256": historical_sha,
                 "size": len(historical)}]
        records = {gate.HARNESS_ROOT + "Cargo.lock": (historical_sha, len(historical))}
        before = self.add_file("/remote/separate-owner-source", "remote/separate-owner-source",
                               {"head": self.head, "root": str(self.root)})
        snapshot = self.add_file("/remote/separate-owner-snapshot", "remote/separate-owner-snapshot", {
            "records": rows,
            "digest": hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        })
        proof = {"schema": "krr-html-performance-build-artifact-v3", "arm": "candidate", "buildExit": 0,
                 "lockSha256": historical_sha, "sourceBeforeRef": before, "sourceSnapshotRef": snapshot}
        ref = self.add_file("/remote/separate-owner-build", "remote/separate-owner-build", proof)
        self.save_transport()
        bundle = gate.Bundle(self.bundle)
        with (
            patch.object(remote_evidence, "LOCK_SHA", "0" * 64),
            patch.object(remote_evidence, "selected_historical_lock",
                         return_value=(historical, historical_sha)) as select,
            patch.object(remote_evidence, "_historical_reference_source", return_value=records),
            patch.object(remote_evidence, "current_source", return_value=records),
            patch.object(remote_evidence.html_performance_owner_lock, "admit_owner_harness_lock",
                         return_value=(controller_current, controller_sha)) as admit,
            patch.object(canonical_gate, "git", return_value=historical.decode()),
        ):
            with self.assertRaisesRegex(ValueError, "remote tool launcher"):
                remote_evidence.validate_remote_candidate_build(
                    bundle, self.root, ref, self.head, historical=selection,
                )
            admit.assert_called_once_with(self.root)
            select.assert_called_once_with(self.root, selection, git_query=None)

            admit.reset_mock()
            admit.return_value = (b"wrong current owner lock", "e" * 64)
            with self.assertRaisesRegex(ValueError, "current lock pin differs"):
                remote_evidence.validate_remote_candidate_build(
                    bundle, self.root, ref, self.head, historical=selection,
                )
            admit.assert_called_once_with(self.root)
