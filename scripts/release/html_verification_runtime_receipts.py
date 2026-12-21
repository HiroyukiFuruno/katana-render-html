from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock, patch

import html_performance_remote_evidence as remote_evidence
import html_verify_endpoints
import html_verify_runtime_identity
from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import json_object


class RuntimeReceiptsTest(MeasurementFixture):
    def test_v3_flags_report_real_cache_and_checkout_changes(self) -> None:
        source = {"path": "/fixed/source", "sha256": "a" * 64}
        snapshot = {"path": "/fixed/snapshot", "sha256": "b" * 64}
        artifact = {"path": "/fixed/artifact", "sha256": "c" * 64}
        fixed = remote_evidence.FixedEpochCandidateOrigin(
            self.head, "d" * 64, "b" * 64, "e" * 64, "c" * 64, "f" * 64, "1" * 64,
        )
        origin: JsonObject = {"bundleManifest": {"path": "/fixed/bundle.json", "sha256": "2" * 64},
            "artifact": artifact, "head": self.head, "source": source, "snapshot": snapshot,
            "binarySha256": fixed.binary_sha256, "lockSha256": fixed.lock_sha256}
        before: JsonObject = {"schema": "krr-html-performance-context-epoch-v3", "epochOrigin": origin,
            "liveCheckout": {"head": "before"}, "inputs": [], "registry": {"version": 1},
            "cache": {"version": 1}, "cacheUnion": {"registry": {"version": 1}, "target": {"version": 1}},
            "scope": {}, "config": [], "preference": {}, "toolContext": {},
            "workerEnvironment": {}, "systemWorkers": {}}
        end: JsonObject = {**before, "liveCheckout": {"head": "after"}, "cache": {"version": 2},
            "cacheUnion": {"registry": {"version": 1}, "target": {"version": 2}}}
        result: JsonObject = {key: True for key in gate.ENDPOINT_FLAGS}
        for key in ("sourceBeforeEqualsEnd", "cacheBeforeEqualsEnd", "cacheUnionBeforeEqualsEnd"):
            result[key] = False
        expected: JsonObject = {"sourcePair": {"schema": "krr-html-performance-source-epoch-v3",
            "epochSourcePair": {"before": source, "snapshot": snapshot}}, "arms": {
                "candidate": {"build_artifact_ref": artifact, "binary_sha256": fixed.binary_sha256,
                    "source_snapshot_sha256": fixed.snapshot_sha256, "lock_sha256": fixed.lock_sha256}}}
        bundle = Mock(spec=gate.Bundle)
        proof: JsonObject = {key: {} for key in ("buildEnvironmentSha256", "toolVersions", "cargoConfigPins",
                                                  "cargoLauncher", "rustcLauncher", "guardPython")}
        bundle.json.side_effect = lambda reference: proof if reference == artifact else {"head": self.head}
        with patch.object(remote_evidence, "validate_fixed_epoch_candidate_origin_reader",
                          return_value=fixed) as verify:
            gate._v3_origin_and_endpoints(bundle, self.root, expected, result, before, end, git_query=None)
            self.assertEqual(verify.call_args.args,
                             (bundle, self.root, origin["bundleManifest"], artifact, self.head))
            bundle.file.side_effect = ValueError("origin bytes differ")
            with self.assertRaisesRegex(ValueError, "origin bytes differ"):
                gate._v3_origin_and_endpoints(bundle, self.root, expected, result, before, end, git_query=None)
            bundle.file.side_effect = None
            forged = {**result, "cacheBeforeEqualsEnd": True}
            with self.assertRaisesRegex(ValueError, "endpoint flag differs"):
                gate._v3_origin_and_endpoints(bundle, self.root, expected, forged, before, end, git_query=None)
            changed_inputs = {**end, "inputs": [{"path": "/changed"}]}
            with self.assertRaisesRegex(ValueError, "endpoint flag differs"):
                gate._v3_origin_and_endpoints(bundle, self.root, expected, result, before, changed_inputs,
                                               git_query=None)

    def test_v3_worker_observations_reject_non_system_dependencies_and_environment(self) -> None:
        import local_macos_tool_provenance as provenance

        pins: dict[str, JsonObject] = {role: {"path": f"/fixed/{role}", "sha256": checksum * 64}
                                      for role, checksum in (("baseline", "a"), ("candidate", "b"))}
        tool: JsonObject = {"platform": "test", "environmentSha256": "c" * 64}
        snapshot = {"path": "/fixed/snapshot", "sha256": "d" * 64}
        expected: JsonObject = {"sourcePair": {"schema": "krr-html-performance-source-epoch-v3",
                                               "epochSourcePair": {"snapshot": snapshot}}}
        observations: JsonObject = {role: {"schema": "krr-html-system-only-worker-observation-v1",
            "worker": pin, "stamp": [1, 2, 0o100755, 10, 3, 4], "platform": "test",
            "environment_sha256": "c" * 64} for role, pin in pins.items()}
        metadata: JsonObject = {"KRR_PERF_RUSTC": "toolContext.rustc",
            "KRR_PERF_CARGO": "toolContext.cargo", "KRR_PERF_ENVIRONMENT_SHA256": "before-context-sha256",
            "KRR_PERF_LOCK_PATH": str(self.root / gate.HARNESS_ROOT / "Cargo.lock"),
            "KRR_PERF_SOURCE_SNAPSHOT_PATH": snapshot["path"]}
        context: JsonObject = {"toolContext": tool, "liveCheckout": {"root": str(self.root)},
            "systemWorkers": observations, "workerEnvironment": {
                "schema": "krr-html-performance-worker-environment-contract-v1",
                "baseEnvironmentSha256": "c" * 64, "metadata": metadata,
                "nonMetadataEnvironmentSha256": "e" * 64, "nonMetadataKeyNames": ["PATH"],
                "nonMetadataKeyNamesSha256": gate._v3_json_digest(["PATH"])}}
        bundle = Mock(spec=gate.Bundle)
        data = self.root / "transport-worker"
        data.write_bytes(b"test bytes")
        bundle.file.return_value = data
        with patch("html_verify_endpoints.execution_binary_refs", return_value=pins), \
             patch.object(provenance, "_native_dependencies", return_value=(["/usr/lib/libSystem.B.dylib"], [])) as parse:
            html_verify_endpoints._v3_worker_observations(bundle, expected, context, {})
            parse.return_value = (["/tmp/injected.dylib"], [])
            with self.assertRaisesRegex(ValueError, "non-system dependencies"):
                html_verify_endpoints._v3_worker_observations(bundle, expected, context, {})
            parse.return_value = ([], [])
            bad_context = {**context, "workerEnvironment": {**json_object(context["workerEnvironment"]),
                           "baseEnvironmentSha256": "0" * 64}}
            with self.assertRaisesRegex(ValueError, "environment contract differs"):
                html_verify_endpoints._v3_worker_observations(bundle, expected, bad_context, {})

    def test_v3_runtime_receipts_bind_attempt_identity_and_environment(self) -> None:
        metadata_keys = sorted(("KRR_PERF_RUSTC", "KRR_PERF_CARGO", "KRR_PERF_ENVIRONMENT_SHA256",
                                "KRR_PERF_LOCK_PATH", "KRR_PERF_SOURCE_SNAPSHOT_PATH"))
        values = {"KRR_PERF_RUSTC": "rustc -vV", "KRR_PERF_CARGO": "cargo -vV",
                  "KRR_PERF_ENVIRONMENT_SHA256": "a" * 64, "KRR_PERF_LOCK_PATH": "/fixed/lock",
                  "KRR_PERF_SOURCE_SNAPSHOT_PATH": "/fixed/snapshot"}
        names = sorted(["PATH", *metadata_keys])
        context: JsonObject = {"workerEnvironment": {"metadata": values,
            "nonMetadataEnvironmentSha256": "b" * 64, "nonMetadataKeyNames": ["PATH"],
            "nonMetadataKeyNamesSha256": gate._v3_json_digest(["PATH"])}, "systemWorkers": {}}
        expected: JsonObject = {"provenance": {"rustc": values["KRR_PERF_RUSTC"],
            "cargo": values["KRR_PERF_CARGO"]}, "endpointRefs": {"before": {"sha256": "a" * 64}},
            "catalogCondition": {"fixture_path": "/fixed/input"}, "operationPlanRef": {"path": "/fixed/plan"},
            "viewport": {"width": 800, "height": 600, "scale": 1}}
        files: dict[str, JsonObject] = {}
        order: list[JsonObject] = []
        for role, checksum in (("baseline", "c"), ("candidate", "d")):
            pin: JsonObject = {"path": f"/fixed/{role}", "sha256": checksum * 64}
            identity: JsonObject = {**pin, "device": 1, "inode": 2, "mode": 0o100755,
                                    "size": 10, "mtimeNs": "3", "ctimeNs": "4"}
            execution: JsonObject = {"schema": "krr-html-worker-runtime-execution-v1",
                "binaryIdentityBefore": identity, "binaryIdentityAfter": identity,
                "actualEnvironmentSha256": "e" * 64, "keyNames": names,
                "keyNamesSha256": gate._v3_json_digest(names), "nonMetadataEnvironmentSha256": "b" * 64,
                "metadataKeys": metadata_keys, "metadataValuesSha256": gate._v3_json_digest(values)}
            json_object(context["systemWorkers"])[role] = {"worker": pin, "stamp": [1, 2, 0o100755, 10, 3, 4]}
            life: JsonObject = {"role": "worker", "exitCode": 0, "identity": {"pid": 123},
                "groupClosed": True, "rawFdsClosed": True, "failure": None, "cleanupFailure": None,
                "argv": [pin["path"], "--worker", "0", "/fixed/input", "/fixed/output",
                         "/fixed/plan", "800", "600", "1"], "runtimeExecution": execution}
            files[f"/{role}-lifecycle"] = life
            attempt: JsonObject = {"sample": 0, "actualExit": 0, "workerStarted": True,
                "binarySha256Before": pin["sha256"], "binarySha256After": pin["sha256"],
                "lifecycle": {"path": f"/{role}-lifecycle"}, "runtimeExecution": execution}
            files[f"/{role}-attempt"] = dict(attempt)
            attempt["attemptRecord"] = {"path": f"/{role}-attempt"}
            order.append({"arm": role, "executable": pin["path"], "output": "/fixed/output",
                          "workerAttempts": [attempt]})
        bundle = Mock(spec=gate.Bundle)
        bundle.file.side_effect = lambda ref: Path(str(json_object(ref)["path"]))
        manifest: JsonObject = {"order": order}
        with patch("html_verify_noncomparable.read_json", side_effect=lambda path: files[str(path)]):
            html_verify_runtime_identity._v3_worker_runtime_execution(bundle, expected, manifest, context)
            candidate = gate._objects(order[1]["workerAttempts"], "candidate attempts")[0]
            candidate_lifecycle = files["/candidate-lifecycle"]
            candidate_execution = json_object(candidate["runtimeExecution"])
            self.assertEqual(gate.validate_worker_runtime_environment(
                candidate_execution, non_metadata_environment_sha="b" * 64,
                metadata_values=values,
            ), "e" * 64)
            with self.assertRaisesRegex(ValueError, "process environment differs"):
                gate.validate_worker_runtime_environment(
                    candidate_execution, non_metadata_environment_sha="0" * 64,
                    metadata_values=values,
                )
            with self.assertRaisesRegex(ValueError, "process environment differs"):
                gate.validate_worker_runtime_environment(
                    candidate_execution, non_metadata_environment_sha="b" * 64,
                    metadata_values=values, non_metadata_key_names=["OTHER"],
                )
            with self.assertRaisesRegex(ValueError, "metadata values differ"):
                gate.validate_worker_runtime_environment(
                    candidate_execution, non_metadata_environment_sha="b" * 64,
                    metadata_values={},
                )
            self.assertEqual(
                gate.validate_v3_worker_runtime_execution(
                    expected, context, "candidate", candidate, candidate_lifecycle,
                    expected_environment_sha="e" * 64,
                ),
                "e" * 64,
            )
            with self.assertRaisesRegex(ValueError, "environment changed"):
                gate.validate_v3_worker_runtime_execution(
                    expected, context, "candidate", candidate, candidate_lifecycle,
                    expected_environment_sha="f" * 64,
                )
            baseline = gate._objects(order[0]["workerAttempts"], "test worker attempts")[0]
            execution = json_object(baseline["runtimeExecution"])
            execution["metadataValuesSha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "process environment differs"):
                html_verify_runtime_identity._v3_worker_runtime_execution(bundle, expected, manifest, context)
            execution["metadataValuesSha256"] = gate._v3_json_digest(values)
            del execution["binaryIdentityBefore"]
            with self.assertRaisesRegex(ValueError, "runtime execution differs"):
                html_verify_runtime_identity._v3_worker_runtime_execution(bundle, expected, manifest, context)
