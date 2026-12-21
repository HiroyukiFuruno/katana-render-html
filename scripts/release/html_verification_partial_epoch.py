from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import json_object_at


class PartialEpochTest(MeasurementFixture):
    def test_partial_epoch_source_requires_matching_independent_build_proofs(self) -> None:
        from html_performance_source_reuse import SourceReuseContext

        old_expected = gate.read_json(self.expected_paths[0])
        bundle = gate.Bundle(self.bundle)
        history = self.root / "docs/performance/html-performance-history.json"
        history.write_text("changed documentation\n")
        subprocess.run(["git", "-C", str(self.root), "add", str(history)], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Unit", "-c",
                        "user.email=unit@example.invalid", "commit", "-qm", "docs"], check=True)
        current_head = gate.git(self.root, "rev-parse", "HEAD").strip()
        current_bundle = Path(self.temp.name) / "v3-current-build"
        shutil.copytree(self.bundle, current_bundle)
        manifest_path = current_bundle / "bundle.json"
        manifest = gate.read_json(manifest_path)
        manifest["head"] = current_head
        manifest_path.write_text(json.dumps(manifest, sort_keys=True))
        proof = gate.PartialEpochCurrentBuild(
            current_bundle, gate.sha256(manifest_path), "common/candidate-build.json",
            gate.sha256(current_bundle / "common/candidate-build.json"),
        )
        old_arm = json_object_at(old_expected, "arms", "candidate")
        common: JsonObject = {key: "fixture" for key in (
            "cargoExecutableSha256", "rustcExecutableSha256", "buildEnvironmentSha256",
            "toolVersions", "cargoConfigPins", "cargoLauncher", "rustcLauncher", "guardPython")}
        common["toolVersions"] = {"rustc": "rustc 1.97\nrelease", "cargo": "cargo 1.97\nrelease"}
        old_proof: JsonObject = {**common, "head": self.head,
            "binarySha256": old_arm["binary_sha256"], "lockSha256": old_arm["lock_sha256"],
            "sourceSnapshotSha256": old_arm["source_snapshot_sha256"]}
        current_proof: JsonObject = {**common, "head": current_head,
            "binarySha256": old_arm["binary_sha256"], "lockSha256": old_arm["lock_sha256"]}
        with patch("html_verify_epoch._validate_build_proof", side_effect=[current_proof, old_proof]) as checked:
            context = gate._verified_partial_epoch_source(bundle, self.root, old_expected, proof)
        self.assertIsInstance(context, SourceReuseContext)
        if not isinstance(context, SourceReuseContext):
            raise AssertionError("partial epoch context differs")
        self.assertEqual(checked.call_count, 2)
        self.assertEqual(context.measured_head, self.head)
        with patch("html_verify_epoch._validate_build_proof", side_effect=[{**current_proof, "binarySha256": "0" * 64}, old_proof]):
            with self.assertRaisesRegex(ValueError, "build differs: binarySha256"):
                gate._verified_partial_epoch_source(bundle, self.root, old_expected, proof)
        with self.assertRaisesRegex(ValueError, "current build bundle differs"):
            gate._verified_partial_epoch_source(
                bundle, self.root, old_expected, proof._replace(manifest_sha256="0" * 64),
            )
        program = self.root / "scripts/release/new-worker.py"
        program.parent.mkdir(parents=True)
        program.write_text("changed program")
        subprocess.run(["git", "-C", str(self.root), "add", str(program)], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Unit", "-c",
                        "user.email=unit@example.invalid", "commit", "-qm", "program"], check=True)
        manifest["head"] = gate.git(self.root, "rev-parse", "HEAD").strip()
        manifest_path.write_text(json.dumps(manifest, sort_keys=True))
        with self.assertRaisesRegex(ValueError, "measurement program source differs"):
            gate._verified_partial_epoch_source(
                bundle, self.root, old_expected, proof._replace(manifest_sha256=gate.sha256(manifest_path)),
            )

    def test_reuse_keeps_original_head_and_rejects_unaccepted_bundle(self) -> None:
        history = self.root / "docs/performance/html-performance-history.json"
        history.write_text("updated fixture\n")
        subprocess.run(["git", "-C", str(self.root), "add", str(history)], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Unit", "-c",
                        "user.email=unit@example.invalid", "commit", "-qm", "history"], check=True)
        eligible = gate.git(self.root, "rev-parse", "HEAD").strip()
        context = gate._verified_reuse_context(self.root, self.head, git_query=None)
        from html_performance_source_reuse import SourceReuseContext
        self.assertIsInstance(context, SourceReuseContext)
        if not isinstance(context, SourceReuseContext):
            raise AssertionError("invalid reuse context")
        self.assertEqual((context.measured_head, context.eligible_head), (self.head, eligible))
        before = gate.read_json(self.bundle / "0/before.json")
        self.assertEqual(gate._source_for_validation(self.root, before, git_query=None,
                                                     reuse_context=context),
                         gate.committed_records(self.root, self.head))
        with self.assertRaisesRegex(ValueError, "bundle is not current HEAD"):
            gate.verify(self.bundle, self.root)
        manifest_sha = gate.sha256(self.bundle / "bundle.json")
        with self.assertRaisesRegex(ValueError, "all 84 catalog conditions"):
            gate.verify_source_reuse(self.bundle, self.root, manifest_sha, self.bundle,
                                     manifest_sha, "common/candidate-build.json", "0" * 64)

    def test_reuse_rejects_tampered_original_bundle_file(self) -> None:
        manifest_sha = gate.sha256(self.bundle / "bundle.json")
        (self.bundle / "common/dom.json").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "transport file hash mismatch"):
            gate.verify_source_reuse(self.bundle, self.root, manifest_sha, self.bundle,
                                     manifest_sha, "common/candidate-build.json", "0" * 64)

    def test_reuse_checks_current_build_bundle_and_proof(self) -> None:
        current_bundle = Path(self.temp.name) / "current-build"
        shutil.copytree(self.bundle, current_bundle)
        measured_sha = gate.sha256(self.bundle / "bundle.json")
        current_sha = gate.sha256(current_bundle / "bundle.json")
        artifact = current_bundle / "common/candidate-build.json"
        artifact_sha = gate.sha256(artifact)
        original = artifact.read_bytes()
        with (patch("html_verify_release._verify", return_value={}),
              patch("html_verify_release._require_formal_release_result"),
              patch("html_verify_release.validate_expected_builds", return_value={"candidate": {}})):
            artifact.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "transport file hash mismatch"):
                gate.verify_source_reuse(self.bundle, self.root, measured_sha, current_bundle,
                                         current_sha, "common/candidate-build.json", artifact_sha)
            artifact.write_bytes(original)
            with self.assertRaisesRegex(ValueError, "unsupported build artifact schema"):
                gate.verify_source_reuse(self.bundle, self.root, measured_sha, current_bundle,
                                         current_sha, "common/candidate-build.json", artifact_sha)
