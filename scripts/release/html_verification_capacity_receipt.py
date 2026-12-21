from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import cast
from unittest.mock import patch

import html_performance_reference as reference_domain
from html_verification_context import gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import json_object


class CapacityReceiptTest(MeasurementFixture):
    def test_frozen_binary_transport_survives_removed_target_and_rejects_tampering(self) -> None:
        selected_path = self.root / "target/release/krr-html-performance-harness"
        frozen_source = self.root / "tmp/frozen/krr-html-performance-harness"
        frozen_source.parent.mkdir(parents=True)
        frozen_source.write_bytes(b"frozen candidate binary")
        checksum = gate.sha256(frozen_source)
        frozen_ref = self.add_file(str(frozen_source), "build/candidate-binary", frozen_source.read_bytes())
        selected_pin = {"path": str(selected_path), "sha256": checksum}
        self.save_transport()
        selected_path.unlink(missing_ok=True)
        bundle = gate.Bundle(self.bundle)
        self.assertEqual(gate._canonical_build_path(selected_pin["path"], "selected binary"), selected_path)
        transported = bundle.file(frozen_ref)
        self.assertEqual(gate.sha256(transported), selected_pin["sha256"])
        self.assertFalse(selected_path.exists())
        transported.write_bytes(b"tampered frozen candidate binary")
        with self.assertRaisesRegex(ValueError, "original pin mismatch"):
            bundle.file(frozen_ref)

    def test_recorded_capacity_state_requires_its_transported_bytes(self) -> None:
        state_ref = self.add_file("/captured/capacity-state.json", "capacity/state.json", b"prebuild state")
        valid_input_ref = self.add_file(
            "/captured/valid-capacity-input.json",
            "capacity/valid-input.json",
            {"stateRef": state_ref},
        )
        invalid_input_ref = self.add_file(
            "/captured/invalid-capacity-input.json",
            "capacity/invalid-input.json",
            {"stateRef": {**state_ref, "sha256": "0" * 64}},
        )
        self.save_transport()
        bundle = gate.Bundle(self.bundle)
        self.assertEqual(
            gate._recorded_capacity_state(bundle, bundle.json(valid_input_ref)),
            (Path(cast(str, state_ref["path"])), cast(str, state_ref["sha256"])),
        )
        with self.assertRaisesRegex(ValueError, "original pin mismatch"):
            gate._recorded_capacity_state(bundle, bundle.json(invalid_input_ref))

    def test_previous_build_receipt_schema_is_rejected(self) -> None:
        expected = json.loads(self.expected_paths[0].read_text())
        source_pair = json_object(expected["sourcePair"])
        proof = {
            "schema": "krr-html-performance-build-artifact-v1",
            "arm": "candidate",
            "buildExit": 0,
            "lockSha256": gate.LOCK_SHA,
            "sourceBeforeRef": source_pair["before"],
            "sourceSnapshotRef": source_pair["snapshot"],
        }
        ref = self.add_file("/captured/old-build.json", "old/build.json", proof)
        self.save_transport()
        bundle = gate.Bundle(self.bundle)
        with self.assertRaisesRegex(ValueError, "unsupported build artifact schema"):
            gate._validate_build_proof(bundle, self.root, ref, "candidate")

    def test_historical_build_uses_selected_lock_and_current_candidate_rejects_it(self) -> None:
        harness = self.root / gate.HARNESS_ROOT
        repository = Path(__file__).resolve().parents[2]
        current = (repository / gate.HARNESS_ROOT / "Cargo.lock").read_bytes()
        (harness / "Cargo.lock").write_bytes(current)
        old = current + b"\n# historical fixture\n"
        old_sha = hashlib.sha256(old).hexdigest()
        selection = reference_domain.ActiveReference(
            "active", self.head, "b" * 64, "c" * 64, {"lockSha256": old_sha},
        )
        before_ref = self.add_file("/captured/source-before.json", "old/source.json", {})
        proof = {"schema": "krr-html-performance-build-artifact-v3", "arm": "candidate",
                 "buildExit": 0, "lockSha256": old_sha, "sourceBeforeRef": before_ref}
        ref = self.add_file("/captured/historical-build.json", "old/historical-build.json", proof)
        self.save_transport()
        bundle = gate.Bundle(self.bundle)
        def query(root: Path, args: Sequence[str], input_bytes: bytes | None, text: bool) -> str | bytes:
            self.assertEqual(root, self.root)
            self.assertIsNone(input_bytes)
            self.assertTrue(text)
            self.assertEqual(tuple(args), ("show", self.head + ":" + gate.HARNESS_ROOT + "Cargo.lock"))
            return old.decode("utf8")
        wrong = selection._replace(build_pins={"lockSha256": "0" * 64})
        current_sha = hashlib.sha256(current).hexdigest()
        with (patch("html_verify_build_proof.LOCK_SHA", current_sha),
              patch("html_verify_build_plan.LOCK_SHA", current_sha)):
            with patch("html_verify_build_proof._historical_reference_source", side_effect=RuntimeError("history reached")):
                with self.assertRaisesRegex(RuntimeError, "history reached"):
                    gate._validate_build_proof(bundle, self.root, ref, "candidate",
                                               historical_reference=selection, git_query=query)
            with self.assertRaisesRegex(ValueError, "build artifact lock differs"):
                gate._validate_build_proof(bundle, self.root, ref, "candidate")
            with self.assertRaisesRegex(ValueError, "historical lock pin differs"):
                gate._validate_build_proof(bundle, self.root, ref, "candidate",
                                           historical_reference=wrong, git_query=query)
            self.assertEqual(gate._runtime_lock_packages(harness, historical_lock=(old, old_sha)),
                             gate._runtime_lock_packages(harness))
            with self.assertRaisesRegex(ValueError, "common lock pin differs"):
                gate._runtime_lock_packages(harness, historical_lock=(old, "0" * 64))
