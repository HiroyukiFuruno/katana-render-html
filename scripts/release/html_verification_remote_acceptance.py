from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import html_performance_attestation as attestation
import html_performance_remote_admission as remote_admission
import html_performance_remote_evidence as remote_evidence
import verify_html_performance_evidence as canonical_gate
from html_verification_acquisition_fixture import AcquisitionFixture
from html_verification_context import JsonObject, gate


class RemoteAcceptanceTest(AcquisitionFixture):
    def test_remote_formal_entry_requires_the_full_recomputed_result_to_match_receipt(self) -> None:
        first = gate.read_json(self.fixture.expected_paths[0])
        candidate = gate._object(gate._object(first["arms"], "fixture arms")["candidate"], "candidate arm")
        build: JsonObject = {"binarySha256": candidate["binary_sha256"],
                             "sourceSnapshotSha256": candidate["source_snapshot_sha256"],
                             "lockSha256": candidate["lock_sha256"]}
        result: JsonObject = {"head": self.fixture.head, "performanceNonregression": True,
                              "memoryPolicyVersion": "html-memory-v6",
                              "htmlStage90": {"acceptance": True, "fontIdentityEquivalence": "established"}}
        with patch.object(attestation, "verify_remote_attestation"), \
             patch.object(remote_evidence, "extract_remote_transport"), \
             patch.object(remote_evidence, "validate_producer_verification_receipt", return_value=result), \
             patch.object(remote_evidence, "validate_remote_candidate_build", return_value=build) as validate_build, \
             patch.object(remote_evidence, "validate_remote_history_baseline", return_value={}), \
             patch.object(canonical_gate, "_require_catalog_attempt_set"), \
             patch.object(canonical_gate, "_verify", return_value=result) as verify:
            verified = remote_admission.verify_authenticated_remote(
                self.fixture.bundle, self.fixture.root / "artifact.zip", self.fixture.root,
                self.repository, {}, "artifact", self.fixture.head)
            self.assertEqual(verified, result)
            self.assertIsInstance(verify.call_args.kwargs["remote_context"], remote_admission.RemoteEvidenceContext)
            self.assertEqual(verify.call_args.kwargs["memory_policy_version"], "html-memory-v6")
            validate_build.return_value = {**build, "lockSha256": "f" * 64}
            with self.assertRaisesRegex(ValueError, "remote candidate arm differs from its build proof"):
                remote_admission.verify_authenticated_remote(
                    self.fixture.bundle, self.fixture.root / "artifact.zip", self.fixture.root,
                    self.repository, {}, "artifact", self.fixture.head)
            validate_build.return_value = build
            verify.return_value = {**result, "head": "b" * 40}
            with self.assertRaisesRegex(ValueError, "remote formal result differs"):
                remote_admission.verify_authenticated_remote(
                    self.fixture.bundle, self.fixture.root / "artifact.zip", self.fixture.root,
                    self.repository, {}, "artifact", self.fixture.head)

    def test_attestation_requires_exact_signed_run_attempt_and_subject(self) -> None:
        archive = self.fixture.root.parent / "attested.zip"
        archive.write_bytes(b"signed artifact")
        repository = "HiroyukiFuruno/katana-render-runtime"
        workflow = ".github/workflows/test-and-build.yml"
        invocation = f"https://github.com/{repository}/actions/runs/101/attempts/2"
        name = "paired-artifact"
        run: JsonObject = {"id": 101, "run_attempt": 2, "head_sha": "a" * 40,
                           "event": "push", "head_branch": "release/v0.4.24", "path": workflow}
        statement: JsonObject = {"predicateType": "https://slsa.dev/provenance/v1",
            "subject": [{"name": name, "digest": {"sha256": gate.sha256(archive)}}],
            "predicate": {"runDetails": {"metadata": {
                "invocationId": invocation}}}}
        source_ref = "refs/heads/release/v0.4.24"
        workflow_uri = f"https://github.com/{repository}/{workflow}@{source_ref}"
        certificate: JsonObject = {"runInvocationURI": invocation,
            "sourceRepositoryDigest": "a" * 40, "buildSignerDigest": "b" * 40, "buildConfigDigest": "c" * 40,
            "sourceRepositoryURI": f"https://github.com/{repository}", "sourceRepositoryRef": source_ref,
            "runnerEnvironment": "github-hosted", "buildSignerURI": workflow_uri, "buildConfigURI": workflow_uri}
        row: JsonObject = {"attestation": {"bundle": True}, "verificationResult": {
            "signature": {"certificate": certificate}, "verifiedTimestamps": [], "statement": statement}}
        def verified() -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess([], 0, stdout=json.dumps([row]), stderr="")
        with patch.object(gate.subprocess, "run", side_effect=lambda *_args, **_kwargs: verified()) as command, \
             patch.object(attestation, "_require_reviewed_workflow_blob"):
            attestation.verify_remote_attestation(archive, self.fixture.root, repository, run, name, "a" * 40)
            argv = command.call_args.args[0]
            self.assertIn("--deny-self-hosted-runners", argv)
            self.assertEqual(argv[argv.index("--signer-workflow") + 1], f"{repository}/{workflow}")
            run["run_attempt"] = 3
            with self.assertRaisesRegex(ValueError, "certificate run or subject differs"):
                attestation.verify_remote_attestation(archive, self.fixture.root, repository, run, name, "a" * 40)
            run["run_attempt"] = 2
            with self.assertRaisesRegex(ValueError, "certificate run or subject differs"):
                attestation.verify_remote_attestation(archive, self.fixture.root, repository, run, "other", "a" * 40)

    def test_pr_attestation_uses_merge_certificate_and_independent_checkout_head(self) -> None:
        archive = self.fixture.root.parent / "pr-attested.zip"
        archive.write_bytes(b"signed artifact")
        repository = "HiroyukiFuruno/katana-render-html"
        workflow = ".github/workflows/html-native.yml"
        head, base, merge, signer, blob = (character * 40 for character in "abcde")
        run: JsonObject = {"id": 101, "run_attempt": 1, "head_sha": head, "event": "pull_request",
                           "head_branch": "release/v0.4.24", "path": workflow,
                           "pull_requests": [{"number": 7, "base": {"sha": base}, "head": {"sha": head}}]}
        ref = "refs/pull/7/merge"
        uri = f"https://github.com/{repository}/{workflow}@{ref}"
        signer_uri = f"https://github.com/{repository}/{workflow}@refs/heads/release/v0.4.24"
        certificate: JsonObject = {"runInvocationURI": f"https://github.com/{repository}/actions/runs/101/attempts/1",
            "sourceRepositoryDigest": merge, "buildSignerDigest": signer, "buildConfigDigest": merge,
            "sourceRepositoryURI": f"https://github.com/{repository}", "sourceRepositoryRef": ref,
            "runnerEnvironment": "github-hosted", "buildSignerURI": signer_uri, "buildConfigURI": uri}
        statement: JsonObject = {"predicateType": "https://slsa.dev/provenance/v1",
            "subject": [{"name": "artifact", "digest": {"sha256": gate.sha256(archive)}}],
            "predicate": {"runDetails": {"metadata": {"invocationId": certificate["runInvocationURI"]}}}}
        row: JsonObject = {"attestation": {"bundle": True}, "verificationResult": {
            "signature": {"certificate": certificate}, "verifiedTimestamps": [], "statement": statement}}
        completed = subprocess.CompletedProcess([], 0, stdout=json.dumps([row]), stderr="")
        commit: JsonObject = {"sha": merge, "parents": [{"sha": base}, {"sha": head}]}
        workflow_paths = {f"repos/{repository}/contents/{workflow}?ref={revision}" for revision in (merge, signer)}

        def github_json(_root: Path, path: str) -> JsonObject:
            if path == f"repos/{repository}/git/commits/{merge}":
                return commit
            self.assertIn(path, workflow_paths)
            return {"type": "file", "path": workflow, "sha": blob}

        with (patch.object(gate.subprocess, "run", return_value=completed) as command,
              patch.object(attestation, "_github_json", side_effect=github_json) as github,
              patch.object(attestation, "git", return_value=blob) as git):
            attestation.verify_remote_attestation(archive, self.fixture.root, repository, run, "artifact", head)
            argv = command.call_args.args[0]
            self.assertEqual(argv[argv.index("--signer-workflow") + 1], f"{repository}/{workflow}")
            self.assertEqual({call.args[1] for call in github.call_args_list if "/contents/" in call.args[1]},
                             workflow_paths)
            self.assertGreaterEqual(git.call_count, len(workflow_paths))
            self.assertTrue(all(call.args == (self.fixture.root, "rev-parse", f"{head}:{workflow}")
                                for call in git.call_args_list))
            for key, value in (("buildSignerURI", signer_uri), ("buildConfigURI", uri)):
                with self.subTest(certificate_field=key):
                    certificate[key] = value.replace("html-native.yml", "test-and-build.yml")
                    completed.stdout = json.dumps([row])
                    with self.assertRaisesRegex(ValueError, "attestation certificate identity differs"):
                        attestation.verify_remote_attestation(archive, self.fixture.root, repository, run, "artifact", head)
                    certificate[key] = value
            completed.stdout = json.dumps([row])
            git.return_value = "0" * 40
            with self.assertRaisesRegex(ValueError, "attested workflow differs from reviewed source"):
                attestation.verify_remote_attestation(archive, self.fixture.root, repository, run, "artifact", head)
            git.return_value = blob
            certificate["runInvocationURI"] = f"https://github.com/{repository}/actions/runs/102/attempts/1"
            completed.stdout = json.dumps([row])
            with self.assertRaisesRegex(ValueError, "certificate run or subject differs"):
                attestation.verify_remote_attestation(archive, self.fixture.root, repository, run, "artifact", head)
