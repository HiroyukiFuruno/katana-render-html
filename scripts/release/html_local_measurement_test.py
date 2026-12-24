from __future__ import annotations

import importlib.metadata
import platform
import unittest
from unittest.mock import patch

import html_local_contract as contract
from html_local_contract import mac
from html_performance_memory_policy import CURRENT_ACCEPTANCE_POLICY_VERSION
import html_performance_source_reuse_cli as reuse_cli
import verify_html_performance_evidence as gate
import html_local_measurement as measurement
from html_local_test_support import LocalHtmlEvidenceFixture


class LocalHtmlMeasurementTests(LocalHtmlEvidenceFixture):
    def test_os_version_and_measurement_host(self) -> None:
        from pathlib import Path
        self.assertTrue(contract.valid_macos_version("27.2"))
        self.assertTrue(contract.valid_macos_version("11.0"))
        self.assertTrue(contract.valid_macos_version("10.15"))
        self.assertFalse(contract.valid_macos_version("27.2-extra"))
        bundle = unittest.mock.Mock()
        bundle.manifest = {"attempts": [{"expected": "expected", "pairManifest": "manifest"}] * 84}
        bundle.json.side_effect = lambda pin: ({"endpointRefs": {"before": "before"}} if pin == "expected" else
                                               {"toolContext": {"platform": "host"}} if pin == "before" else
                                               {"platform": "host"})
        with patch.object(gate, "Bundle", return_value=bundle):
            measurement.require_measurement_host(Path("/unused"), "host")
            with self.assertRaisesRegex(ValueError, "platform differs"):
                measurement.require_measurement_host(Path("/unused"), "other")

    def test_collector_never_accepts_failed_formal_verification(self) -> None:
        from contextlib import ExitStack
        from pathlib import Path
        with ExitStack() as stack:
            for platform_target, platform_value in (("system", "Darwin"), ("machine", "arm64")):
                stack.enter_context(patch.object(platform, platform_target, return_value=platform_value))
            for mac_target, mac_value in (("macos_product_version", "15.0"),
                                  ("require_standard_index_flags", None), ("git_status", ""),
                                  ("workflow_scope_supported", True), ("head_worktree_bytes_digest", "source"),
                                  ("workflow_digest", self.workflow), ("gh_token", "token"),
                                  ("canonical_owner", "owner"), ("validate_pr", ("b" * 40, "c" * 40))):
                stack.enter_context(patch.object(mac, mac_target, return_value=mac_value))
            stack.enter_context(patch.object(mac, "run_git", side_effect=lambda *args:
                                            "b" * 40 if args[0] == "merge-base" else "c" * 40))
            api = stack.enter_context(patch.object(mac, "api_request", return_value={"login": "owner"}))
            stack.enter_context(patch.object(gate, "sha256", return_value="d" * 64))
            stack.enter_context(patch.object(measurement, "installed_identity", return_value="f" * 64))
            verifier = stack.enter_context(patch.object(gate, "verify", side_effect=ValueError("failed")))
            with self.assertRaisesRegex(ValueError, "failed"):
                measurement.collect("owner/repo", 3, Path("/unused"))
            verifier.assert_called_once_with(Path("/unused"), contract.OWNER_ROOT,
                                              memory_policy_version=CURRENT_ACCEPTANCE_POLICY_VERSION)
            self.assertTrue(all(call.args[1] != "POST" for call in api.call_args_list))

    def test_collector_requires_current_memory_policy_for_fresh_and_rejects_legacy_results(self) -> None:
        from contextlib import ExitStack
        from pathlib import Path
        formal: dict[str, object] = {
            "head": "c" * 40, "conditions": 84, "candidateConditions": 84,
            "checks": 1680, "memoryPolicyVersion": CURRENT_ACCEPTANCE_POLICY_VERSION,
            "retainedMemoryConditions": 84, "memoryPolicyAssessments": [{}] * 84,
        }
        with ExitStack() as stack:
            for name, value in (("system", "Darwin"), ("machine", "arm64"), ("platform", "host")):
                stack.enter_context(patch.object(platform, name, return_value=value))
            mac_patches: tuple[tuple[str, object], ...] = (
                ("macos_product_version", "27.2"),
                ("require_standard_index_flags", None), ("git_status", ""),
                ("workflow_scope_supported", True),
                ("head_worktree_bytes_digest", "source"),
                ("workflow_digest", self.workflow), ("gh_token", "token"),
                ("canonical_owner", "owner"), ("validate_pr", ("b" * 40, "c" * 40)),
                ("base_is_merged", True), ("utc_now", "2027-01-01T00:00:00Z"),
            )
            for patch_name, patch_return_value in mac_patches:
                stack.enter_context(patch.object(mac, patch_name, return_value=patch_return_value))
            stack.enter_context(patch.object(mac, "run_git", side_effect=lambda *args:
                                            "b" * 40 if args[0] == "merge-base" else "c" * 40))
            stack.enter_context(patch.object(mac, "api_request", return_value={"login": "owner"}))
            stack.enter_context(patch.object(gate, "sha256", return_value="d" * 64))
            stack.enter_context(patch.object(measurement, "installed_identity", return_value="f" * 64))
            stack.enter_context(patch.object(measurement, "require_measurement_host"))
            stack.enter_context(patch.object(importlib.metadata, "version", return_value="1.18.1"))
            verify = stack.enter_context(patch.object(gate, "verify", return_value=formal))
            require_current = stack.enter_context(patch.object(
                gate, "_require_cli_current_memory", wraps=gate._require_cli_current_memory))
            measurement.collect("owner/repo", 3, Path("/unused"))
            verify.assert_called_once_with(Path("/unused"), contract.OWNER_ROOT,
                                           memory_policy_version=CURRENT_ACCEPTANCE_POLICY_VERSION)
            require_current.assert_called_once_with(formal, reused=False)

        with self.assertRaisesRegex(ValueError, "retained memory"):
            gate._require_cli_current_memory({}, reused=False)
        legacy: gate.JsonObject = {
            "memoryPolicyVersion": "html-memory-v6", "retainedMemoryConditions": 84,
            "memoryPolicyAssessments": [{}] * 84,
        }
        with self.assertRaisesRegex(ValueError, "retained memory"):
            gate._require_cli_current_memory(legacy, reused=False)

    def test_reuse_projection_binds_measured_result_and_eligibility(self) -> None:
        from contextlib import ExitStack
        from pathlib import Path
        measured, request = Path("/bundle"), Path("/request")
        old, head = "a" * 40, "c" * 40
        formal: dict[str, object] = {"head": old, "conditions": 84,
                                      "candidateConditions": 84, "checks": 1680,
                                      "memoryPolicyVersion": CURRENT_ACCEPTANCE_POLICY_VERSION,
                                      "retainedMemoryConditions": 84,
                                      "memoryPolicyAssessments": [{}] * 84}
        reused: dict[str, object] = {"measuredHead": old, "eligibleHead": head,
                                      "reuseEligibility": True, "measuredResult": formal,
                                      "reuseKind": "test-source-artifact-equivalence-v1"}
        with ExitStack() as stack:
            for platform_name, platform_value in (("system", "Darwin"), ("machine", "arm64"), ("platform", "host")):
                stack.enter_context(patch.object(platform, platform_name, return_value=platform_value))
            mac_values: list[tuple[str, object]] = [("macos_product_version", "27.2"),
                ("require_standard_index_flags", None), ("git_status", ""),
                ("workflow_scope_supported", True), ("head_worktree_bytes_digest", "source"),
                ("workflow_digest", self.workflow), ("gh_token", "token"), ("canonical_owner", "owner"),
                ("validate_pr", ("b" * 40, head)), ("base_is_merged", True), ("utc_now", "2027-01-01T00:00:00Z")]
            for mac_name, mac_value in mac_values:
                stack.enter_context(patch.object(mac, mac_name, return_value=mac_value))
            stack.enter_context(patch.object(mac, "run_git", side_effect=lambda *args:
                                            "b" * 40 if args[0] == "merge-base" else head))
            stack.enter_context(patch.object(mac, "api_request", return_value={"login": "owner"}))
            digest = stack.enter_context(patch.object(gate, "sha256", return_value="f" * 64))
            stack.enter_context(patch.object(gate, "Bundle", return_value=unittest.mock.Mock(manifest={"head": old})))
            stack.enter_context(patch.object(gate, "_require_formal_release_result"))
            require_current = stack.enter_context(patch.object(
                gate, "_require_cli_current_memory", wraps=gate._require_cli_current_memory))
            stack.enter_context(patch.object(measurement, "require_measurement_host"))
            stack.enter_context(patch.object(measurement, "installed_identity", return_value="d" * 64))
            stack.enter_context(patch.object(importlib.metadata, "version", return_value="1.18.1"))
            verify = stack.enter_context(patch.object(reuse_cli, "verify_reuse_request", return_value=reused))
            result = measurement.collect("owner/repo", 3, measured, request)
            self.assertEqual(result["measured_head"], old)
            self.assertEqual(result["eligibility_sha256"], "f" * 64)
            self.assertEqual(result["verification_kind"], "test-source-artifact-equivalence-v1")
            verify.assert_called_with(request, contract.OWNER_ROOT, expected_measured_dir=measured,
                                      expected_measured_manifest_sha256="f" * 64,
                                      expected_request_sha256="f" * 64,
                                      memory_policy_version=CURRENT_ACCEPTANCE_POLICY_VERSION)
            require_current.assert_called_with(formal, reused=False)
            reused["reuseKind"] = "program-source-artifact-equivalence-v1"
            self.assertEqual(measurement.collect("owner/repo", 3, measured, request)["verification_kind"],
                             "program-source-artifact-equivalence-v1")
            reused["reuseKind"] = "binary-bound-product-source-equivalence-v1"
            self.assertEqual(measurement.collect("owner/repo", 3, measured, request)["verification_kind"],
                             "binary-bound-product-source-equivalence-v1")
            reused["reuseKind"] = "unknown-artifact-equivalence-v1"
            with self.assertRaisesRegex(ValueError, "unsupported reuse kind"):
                measurement.collect("owner/repo", 3, measured, request)
            reused.pop("reuseKind")
            self.assertEqual(measurement.collect("owner/repo", 3, measured, request)["verification_kind"],
                             "documentation-source-reuse-v1")
            reused["eligibleHead"] = "e" * 40
            with self.assertRaisesRegex(ValueError, "PR head"):
                measurement.collect("owner/repo", 3, measured, request)
            reused["eligibleHead"] = head
            formal["conditions"] = 83
            with self.assertRaisesRegex(mac.EvidenceError, "formal HTML84"):
                measurement.collect("owner/repo", 3, measured, request)
            formal["conditions"] = 84
            digest.side_effect = ["f" * 64, "f" * 64, "0" * 64]
            with self.assertRaisesRegex(ValueError, "request changed"):
                measurement.collect("owner/repo", 3, measured, request)


if __name__ == "__main__":
    unittest.main()
