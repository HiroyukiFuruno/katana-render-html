from __future__ import annotations

import tempfile
from pathlib import Path

import html_performance_reference as reference
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_catalog import CatalogFixture


class ArmIdentityTest(CatalogFixture):
    def test_reference_parent_arm_keeps_original_source_role_and_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            baseline_binary = root / "baseline"
            candidate_binary = root / "candidate"
            baseline_binary.write_bytes(b"baseline")
            candidate_binary.write_bytes(b"candidate")
            parent = reference.ReferenceParentProof(
                reference.REFERENCE_ROLE, "candidate", "3" * 40,
                "a" * 64, gate.sha256(baseline_binary), reference.PARENT_LOCK_SHA256,
                "d" * 64, "e" * 64, "f" * 64, (),
                root / "parent-build.json", baseline_binary,
            )
            contract = reference.reference_parent_contract(parent)
            builds = {
                "baseline": producer.ArmBuildResult([], baseline_binary,
                                                     gate.sha256(baseline_binary), {}, []),
                "candidate": producer.ArmBuildResult([], candidate_binary,
                                                      gate.sha256(candidate_binary),
                                                      {"lockSha256": gate.LOCK_SHA}, []),
            }
            refs: dict[str, typed_producer.FilePin] = {
                arm: {"path": str(root / (arm + ".json")), "sha256": "b" * 64}
                for arm in builds
            }
            arms = producer.expected_arm_pins(
                builds, "c" * 64, refs, reference_parent=parent,
                reference_contract=contract,
            )
            self.assertEqual(set(arms), {reference.REFERENCE_ROLE, "candidate"})
            self.assertEqual(arms[reference.REFERENCE_ROLE]["source_snapshot_sha256"], "a" * 64)
            self.assertEqual(arms[reference.REFERENCE_ROLE]["lock_sha256"], reference.PARENT_LOCK_SHA256)
            self.assertEqual(arms["candidate"]["source_snapshot_sha256"], "c" * 64)
            self.assertEqual(arms["candidate"]["lock_sha256"], gate.LOCK_SHA)
            fresh_contract: gate.JsonObject = {"role": "fresh-history-source-record",
                "armId": "fresh-history-source-record", "recordId": "record",
                "referenceKind": "fresh-history-source", "originalArm": "candidate", "publishedSdk": False}
            builds["baseline"] = builds["baseline"]._replace(proof={"lockSha256": "d" * 64})
            fresh_arms = producer.expected_arm_pins(
                builds, "c" * 64, refs, reference_contract=fresh_contract,
                fresh_snapshot_sha256="e" * 64, fresh_lock_sha256="d" * 64)
            self.assertEqual(fresh_arms["fresh-history-source-record"]["lock_sha256"], "d" * 64)
            with self.assertRaisesRegex(ValueError, "fresh reference build lock differs"):
                producer.expected_arm_pins(builds, "c" * 64, refs, reference_contract=fresh_contract,
                                           fresh_snapshot_sha256="e" * 64, fresh_lock_sha256="0" * 64)
            self.assertEqual(fresh_arms["fresh-history-source-record"]["source_snapshot_sha256"], "e" * 64)
            self.assertEqual(fresh_arms["candidate"]["source_snapshot_sha256"], "c" * 64)
            self.assertEqual(fresh_arms["fresh-history-source-record"]["binary_sha256"], gate.sha256(baseline_binary))

    def test_candidate_arm_keeps_admitted_build_lock(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            binary = Path(temporary).resolve() / "candidate"
            binary.write_bytes(b"candidate")
            owner_sha = "a" * 64
            build = producer.ArmBuildResult(
                [], binary, gate.sha256(binary), {"lockSha256": owner_sha}, [],
            )
            arms = producer.expected_arm_pins(
                {"candidate": build}, "b" * 64,
                {"candidate": {"path": "/candidate.json", "sha256": "c" * 64}},
            )
            self.assertEqual(arms["candidate"]["lock_sha256"], owner_sha)

    def test_planned_reference_binary_requires_exact_authenticated_transport(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            physical = root / "transported"
            alias = root / "alias"
            physical.write_bytes(b"binary")
            alias.write_bytes(b"binary")
            sha = gate.sha256(physical)
            logical = str(root / "original")
            frozen = {"path": logical, "sha256": sha}
            binary: gate.JsonObject = {"path": str(physical), "sha256": sha}
            parent = reference.ReferenceParentProof(
                reference.REFERENCE_ROLE, "candidate", "3" * 40, "a" * 64, sha, gate.LOCK_SHA,
                "d" * 64, "e" * 64, "f" * 64, (reference.FilePin(logical, sha),),
                root / "build", physical, transport_sources=((logical, physical),))
            producer._validate_planned_executable({"frozenBinary": frozen}, binary, reference_proof=parent)
            with self.assertRaises(ValueError):
                producer._validate_planned_executable(
                    {"frozenBinary": {**frozen, "sha256": "invalid"}}, binary, reference_proof=parent)
            for changed in (parent._replace(transport_sources=((logical, alias),)),
                            parent._replace(dependency_refs=()),
                            parent._replace(binary_sha256="0" * 64)):
                with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "planned executable differs"):
                    producer._validate_planned_executable({"frozenBinary": frozen}, binary, reference_proof=changed)
            with self.assertRaisesRegex(ValueError, "planned executable differs"):
                producer._validate_planned_executable({"frozenBinary": frozen}, binary)
            with self.assertRaisesRegex(ValueError, "planned executable differs"):
                producer._validate_planned_executable({"frozenBinary": frozen},
                    {"path": str(alias), "sha256": sha}, reference_proof=parent)
            physical.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "planned executable differs"):
                producer._validate_planned_executable({"frozenBinary": frozen}, binary, reference_proof=parent)
