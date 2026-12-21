from __future__ import annotations

import hashlib
from unittest.mock import patch

import html_performance_owner_lock
import html_performance_reference as reference_domain
from html_verification_context import gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import json_text


class BuildHistoryTest(MeasurementFixture):
    def test_build_only_accepts_only_the_admitted_owner_lock(self) -> None:
        owner_bytes = (self.root / gate.HARNESS_ROOT / "Cargo.lock").read_bytes() + b"\n# owner fixture\n"
        owner_sha = hashlib.sha256(owner_bytes).hexdigest()
        relative_path = "owner/build.json"
        pin = self.add_file("/captured/owner/build.json", relative_path, {"lockSha256": owner_sha})
        self.save_transport()
        bundle_sha = gate.sha256(self.bundle / "bundle.json")
        verified = {"binarySha256": "b" * 64, "head": self.head,
                    "sourceSnapshotSha256": "c" * 64, "lockSha256": owner_sha,
                    "buildArtifactSha256": json_text(pin["sha256"]), "cargoExecutableSha256": "d" * 64}
        with (
            patch.object(html_performance_owner_lock, "admit_owner_harness_lock",
                         return_value=(owner_bytes, owner_sha)) as admit,
            patch("html_verify_candidate._validate_build_proof", return_value=verified) as validate,
        ):
            with self.assertRaises(ValueError):
                gate.validate_candidate_build_proof(self.bundle, self.root, bundle_sha, relative_path, "0" * 64)
            admit.assert_not_called()
            result = gate.validate_candidate_build_proof(self.bundle, self.root, bundle_sha, relative_path,
                                                        json_text(pin["sha256"]))
            admit.assert_called_once_with(self.root)
            self.assertEqual(validate.call_args.kwargs["owner_lock"], (owner_bytes, owner_sha))
            self.assertEqual(result["lockSha256"], owner_sha)
            validate.reset_mock()
            admit.return_value = (b"different lock", hashlib.sha256(b"different lock").hexdigest())
            with self.assertRaisesRegex(ValueError, "unapproved owner harness lock"):
                gate.validate_candidate_build_proof(self.bundle, self.root, bundle_sha, relative_path,
                                                   json_text(pin["sha256"]))
            validate.assert_not_called()

    def test_historical_build_has_a_separate_owner_controller_lock(self) -> None:
        controller = (self.root / gate.HARNESS_ROOT / "Cargo.lock").read_bytes()
        controller_sha = hashlib.sha256(controller).hexdigest()
        historical = controller + b"\n# historical fixture\n"
        historical_sha = hashlib.sha256(historical).hexdigest()
        source_root = self.root / "tmp/reference"
        lock = source_root / gate.HARNESS_ROOT / "Cargo.lock"
        lock.parent.mkdir(parents=True)
        lock.write_bytes(historical)
        selection = reference_domain.ActiveReference("active", self.head, "b" * 64, "c" * 64,
                                                     {"lockSha256": historical_sha})
        reference = self.add_file("/history/build.json", "selected/build.json", {
            "schema": "krr-html-performance-build-artifact-v3", "arm": "candidate", "buildExit": 0,
            "lockSha256": historical_sha, "referenceRole": "fresh-history-source",
            "sourceBeforeRef": self.add_file("/history/source.json", "selected/source.json", {"root": str(source_root)}),
        })
        self.save_transport()
        bundle = gate.Bundle(self.bundle)
        with (
            patch("html_verify_build_proof.LOCK_SHA", "0" * 64),
            patch.object(html_performance_owner_lock, "admit_owner_harness_lock",
                         return_value=(controller, controller_sha)) as admit,
            patch("html_verify_build_proof.selected_historical_lock", return_value=(historical, historical_sha)) as select,
            patch("html_verify_build_proof._historical_reference_source",
                         side_effect=ValueError("reached historical source validation")),
        ):
            # A valid lock pair reaches validation of the separately bound controller source.
            with self.assertRaisesRegex(ValueError, "controller source reference"):
                gate._validate_build_proof(bundle, self.root, reference, "candidate",
                                           historical_reference=selection, fresh_source_root=source_root)
            lock.write_bytes(controller)
            with self.assertRaisesRegex(ValueError, "build artifact lock differs"):
                gate._validate_build_proof(bundle, self.root, reference, "candidate",
                                           historical_reference=selection, fresh_source_root=source_root)
            with self.assertRaisesRegex(ValueError, "reached historical source validation"):
                gate._validate_build_proof(bundle, self.root, reference, "candidate",
                                           historical_reference=selection)
            admit.assert_called_with(self.root)
            select.assert_called_with(self.root, selection, git_query=None)
            select.return_value = (controller, controller_sha)
            with self.assertRaisesRegex(ValueError, "build artifact lock differs"):
                gate._validate_build_proof(bundle, self.root, reference, "candidate",
                                           historical_reference=selection)
