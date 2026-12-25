from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch

import html_performance_owner_lock
import html_performance_remote_evidence as remote_evidence
from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture


class ReuseIdentityTest(MeasurementFixture):
    def test_reuse_rechecks_real_replace_refs_after_inner_verification(self) -> None:
        from html_performance_source_reuse import SourceReuseContext

        source = self.root / "source.rs"
        source.write_text("fn main() { println!(\"changed\"); }\n")
        subprocess.run(["git", "-C", str(self.root), "add", str(source)], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Unit", "-c",
                        "user.email=unit@example.invalid", "commit", "-qm", "current"], check=True)
        current_head = gate.git(self.root, "rev-parse", "HEAD").strip()
        current_bundle = Path(self.temp.name) / "current-build"
        shutil.copytree(self.bundle, current_bundle)
        current_manifest = current_bundle / "bundle.json"
        manifest = gate.read_json(current_manifest)
        manifest["head"] = current_head
        current_manifest.write_text(json.dumps(manifest, sort_keys=True))
        measured_sha = gate.sha256(self.bundle / "bundle.json")
        current_sha = gate.sha256(current_manifest)
        artifact = current_bundle / "common/candidate-build.json"
        artifact_sha = gate.sha256(artifact)
        context = SourceReuseContext(self.head, current_head, {}, (), False)
        build: JsonObject = {"head": current_head, "binarySha256": "a" * 64, "lockSha256": "b" * 64,
                             "cargoExecutableSha256": "c" * 64, "rustcExecutableSha256": "d" * 64}

        def add_replace(_result: object) -> None:
            subprocess.run(["git", "-C", str(self.root), "replace", self.head, current_head], check=True)

        with (patch("html_verify_release._verified_reuse_context", return_value=context) as source_context,
              patch("html_verify_release._verify", return_value={}) as inner_verify,
              patch("html_verify_release._require_formal_release_result", side_effect=add_replace),
              patch("html_verify_release.validate_expected_builds", return_value={"candidate": build}),
              patch("html_verify_release._validate_build_proof", return_value=build) as build_verify):
            with self.assertRaisesRegex(ValueError, "Git replacement refs"):
                gate.verify_source_reuse(self.bundle, self.root, measured_sha, current_bundle,
                                         current_sha, "common/candidate-build.json", artifact_sha)
            inner_verify.assert_called_once()
            build_verify.assert_called_once()
            self.assertIs(build_verify.call_args.kwargs["admit_current_owner_lock"], True)
            self.assertEqual(source_context.call_count, 2)

    def test_reuse_admits_owner_lock_only_for_the_current_candidate(self) -> None:
        lock = self.root / gate.HARNESS_ROOT / "Cargo.lock"
        owner_bytes = lock.read_bytes()
        owner_sha = gate.sha256(lock)
        proof_path = Path(self.temp.name) / "admitted-owner-build.json"
        proof = {"schema": "krr-html-performance-build-artifact-v3", "arm": "candidate",
                 "buildExit": 0, "lockSha256": owner_sha, "sourceBeforeRef": {}}
        proof_path.write_text(json.dumps(proof))
        reader = Mock(spec=gate.Bundle)
        reader.file.return_value = proof_path
        reader.json.side_effect = ValueError("reached source evidence validation")

        with (patch("html_verify_build_proof.LOCK_SHA", "0" * 64),
              patch.object(html_performance_owner_lock, "admit_owner_harness_lock",
                           return_value=(owner_bytes, owner_sha)) as admit):
            with self.assertRaisesRegex(ValueError, "build artifact lock differs"):
                gate._validate_build_proof(reader, self.root, {}, "candidate")
            admit.assert_not_called()
            with self.assertRaisesRegex(ValueError, "reached source evidence validation"):
                gate._validate_build_proof(
                    reader, self.root, {}, "candidate", admit_current_owner_lock=True,
                )
            admit.assert_called_once_with(self.root)
            reader.json.reset_mock()
            for wrong in ("head closure mismatch", "owner bytes mismatch", "proof digest mismatch"):
                with self.subTest(wrong=wrong):
                    admit.side_effect = (
                        ValueError("immutable HTML performance parent lock is unavailable")
                        if wrong == "head closure mismatch" else None)
                    admit.return_value = (b"different owner lock" if wrong == "owner bytes mismatch"
                                          else owner_bytes, owner_sha)
                    proof["lockSha256"] = "f" * 64 if wrong == "proof digest mismatch" else owner_sha
                    proof_path.write_text(json.dumps(proof))
                    with self.assertRaisesRegex(ValueError, "lock .*unavailable|harness lock differs|artifact lock differs"):
                        gate._validate_build_proof(
                            reader, self.root, {}, "candidate", admit_current_owner_lock=True,
                        )
                    reader.json.assert_not_called()

    def test_v3_formal_requires_current_proof_and_shared_fixed_inputs(self) -> None:
        from html_performance_source_reuse import SourceReuseContext

        context = SourceReuseContext(self.head, self.head, {}, (), True)
        pair: JsonObject = {"schema": "krr-html-performance-source-epoch-v3",
                            "epochSourcePair": {"before": "fixed"}}
        first: JsonObject = {"catalogCondition": {"condition_id": "case"},
                             "sourcePair": pair, "arms": {"candidate": "fixed"}}
        rows = [dict(first) for _ in range(84)]
        attempts: list[JsonObject] = [{"expected": index} for index in range(84)]
        bundle = Mock(spec=gate.Bundle)
        bundle.manifest = {"head": self.head, "attempts": attempts}
        bundle.json.side_effect = lambda index: rows[index]
        with (patch("html_verify_measurements.Bundle", return_value=bundle),
              patch("html_verify_measurements._verified_reuse_context", return_value=context),
              patch("html_verify_measurements._verified_v3_reuse_context", return_value=context),
              patch("html_verify_measurements._require_catalog_attempt_set")):
            with self.assertRaisesRegex(ValueError, "current build equivalence"):
                gate._verify(self.bundle, self.root, require_catalog=True)
            for key, changed in (
                ("arms", {"candidate": "other"}),
                ("sourcePair", {**pair, "epochSourcePair": {"before": "other"}}),
            ):
                with self.subTest(key=key):
                    rows[-1] = {**first, key: changed}
                    with self.assertRaisesRegex(ValueError, "do not share the fixed build and source"):
                        gate._verify(self.bundle, self.root, require_catalog=True, reuse_context=context)
                    rows[-1] = dict(first)

    def test_v3_origin_rejects_changed_transported_proof_bytes(self) -> None:
        manifest = self.add_file("/fixed/bundle.json", "v3/origin-manifest.json", {"files": []})
        artifact = self.add_file("/fixed/artifact", "v3/origin-artifact.json", {"arm": "candidate"})
        self.save_transport()
        bundle = gate.Bundle(self.bundle)
        origin: JsonObject = {"bundleManifest": manifest, "artifact": artifact, "head": self.head}
        context: JsonObject = {"schema": "krr-html-performance-context-epoch-v3",
                               "epochOrigin": origin}
        (self.bundle / "v3/origin-artifact.json").write_bytes(b"tampered")
        with patch.object(remote_evidence, "validate_fixed_epoch_candidate_origin_reader") as validate:
            with self.assertRaisesRegex(ValueError, "original pin mismatch"):
                gate._v3_origin_and_endpoints(bundle, self.root, {}, {}, context, context, git_query=None)
            validate.assert_not_called()

    def test_v3_source_reuse_rejects_changed_current_build_identity(self) -> None:
        from html_performance_source_reuse import SourceReuseContext

        context = SourceReuseContext(self.head, self.head, {}, (), False)
        expected: JsonObject = {"sourcePair": {"schema": "krr-html-performance-source-epoch-v3"},
                                "endpointRefs": {"before": "before", "end": "end"}}
        bundle = Mock(spec=gate.Bundle)
        bundle.manifest = {"head": self.head, "attempts": [{"expected": "expected", "result": "result"}]}
        bundle.json.side_effect = lambda key: expected if key == "expected" else {}
        bundle.relative_reference.return_value = {"path": "/current", "sha256": "a" * 64}
        keys = ("binarySha256", "lockSha256", "cargoExecutableSha256", "rustcExecutableSha256",
                "buildEnvironmentSha256", "toolVersions", "cargoConfigPins", "cargoLauncher",
                "rustcLauncher", "guardPython")
        old: JsonObject = {key: "original" for key in keys}
        manifest_sha = gate.sha256(self.bundle / "bundle.json")
        with (patch("html_verify_release.Bundle", return_value=bundle),
              patch("html_verify_builds.Bundle", return_value=bundle),
              patch("html_verify_release._verified_reuse_context", return_value=context),
              patch("html_verify_builds._verified_v3_reuse_context", return_value=context),
              patch("html_verify_release._verify", return_value={}),
              patch("html_verify_release._require_formal_release_result"),
              patch("html_verify_builds._v3_origin_and_endpoints", return_value=(context, old))):
            for key in ("binarySha256", "lockSha256", "cargoConfigPins", "buildEnvironmentSha256"):
                with self.subTest(key=key), \
                     patch("html_verify_builds._validate_build_proof", return_value={**old, "head": self.head, key: "changed"}):
                    with self.assertRaisesRegex(ValueError, "measured and current build differ: " + key):
                        gate.verify_source_reuse(self.bundle, self.root, manifest_sha, self.bundle,
                                                 manifest_sha, "artifact", "a" * 64)
