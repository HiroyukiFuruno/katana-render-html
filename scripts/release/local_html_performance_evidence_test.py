from __future__ import annotations

import copy
import json
import subprocess
import time
import unittest
from unittest.mock import patch

import html_local_contract as contract
from html_local_contract import mac
import local_html_performance_evidence as proof
from shared_native_coverage import native_coverage_import_path, require_native_coverage_module
import verify_html_performance_evidence as gate
import html_local_receipt as receipt
from html_local_test_support import LocalHtmlEvidenceFixture


class LocalHtmlPerformanceEvidenceTests(LocalHtmlEvidenceFixture):
    def test_requires_exact_identity_and_formal_scope(self) -> None:
        self.assertTrue(self.accepted(self.comment))
        for key, bad in (("head_sha", "f" * 40), ("base_sha", "f" * 40),
                         ("conditions", 83), ("candidate_conditions", 83),
                         ("checks", 1), ("formal_pass", False), ("scope_sha256", "0" * 64), ("os_version", "invalid"),
                         ("memory_policy_version", "html-memory-v6"),
                         ("tools", {"python": "3", "scipy": "wrong", "runtime_sha256": "f" * 64})):
            payload = {**self.payload, key: bad}
            comment = {**self.comment, "body": contract.MARKER + "\n" + json.dumps(payload)}
            self.assertFalse(self.accepted(comment), key)
        changed = copy.deepcopy(self.comment)
        changed["updated_at"] = "2020-01-01T00:00:00Z"
        self.assertFalse(self.accepted(changed))
        changed = copy.deepcopy(self.comment)
        changed["user"] = {"login": "other"}
        self.assertFalse(self.accepted(changed))
        self.now += mac.FRESHNESS_SECONDS + 1
        self.assertFalse(self.accepted(self.comment))

    def test_ci_accepts_local_version_at_most_one_major_ahead(self) -> None:
        for host, accepted in (("26.4", True), ("27.0.1", True), ("25.5", False),
                               ("28.0", False), ("unknown", False)):
            with self.subTest(host=host):
                self.assertEqual(receipt.valid(self.comment, "owner/repo", 3, "b" * 40,
                                            "c" * 40, self.workflow, "owner", self.now,
                                            hosted_macos=host), accepted)

    def test_v026_visual_api_never_satisfies_performance_or_other_version(self) -> None:
        visual = self.visual_payload(contract.V026_VISUAL_KIND)
        comment = {**self.comment, "body": contract.MARKER + "\n" + json.dumps(visual)}
        with (patch.object(mac, "workflow_scope_supported", return_value=True),
              patch.object(mac, "gh_token", return_value="token"),
              patch.object(mac, "api_request", return_value={}),
              patch.object(mac, "canonical_owner", return_value="owner"),
              patch.object(mac, "validate_pr", return_value=("b" * 40, "c" * 40)),
              patch.object(mac, "base_is_merged", return_value=True),
              patch.object(mac, "workflow_digest", return_value=self.workflow),
              patch.object(mac, "read_comments_api", return_value=[comment]),
              patch.object(time, "time", return_value=self.now),
              patch.object(proof, "workspace_version", return_value="0.4.26"),
              patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                  ["bash"], 0, "deferred-to-issue-106\n", "")) as mode):
            args = ("owner/repo", 3, "b" * 40, "c" * 40)
            self.assertTrue(proof.verify_from_api(*args, visual=True))
            self.assertFalse(proof.verify_from_api(*args))
            mode.return_value = subprocess.CompletedProcess(["bash"], 0, "required\n", "")
            self.assertFalse(proof.verify_from_api(*args, visual=True))
            mode.return_value = subprocess.CompletedProcess(["bash"], 0, "deferred-to-issue-106\n", "")
            with patch.object(proof, "workspace_version", return_value="0.4.25"):
                self.assertFalse(proof.verify_from_api(*args, visual=True))
            for key, bad in (("base_sha", "0" * 40), ("head_sha", "0" * 40),
                             ("workflow_sha256", "0" * 64), ("source_digest", "invalid"),
                             ("scope_sha256", contract.visual_scope(self.workflow, contract.DEFERRED_VISUAL_KIND))):
                altered = {**visual, key: bad}
                comment["body"] = contract.MARKER + "\n" + json.dumps(altered)
                self.assertFalse(proof.verify_from_api(*args, visual=True), key)
            comment["body"] = contract.MARKER + "\n" + json.dumps(visual)
            comment["user"] = {"login": "other"}
            self.assertFalse(proof.verify_from_api(*args, visual=True))

    def test_owner_api_double_read_rejects_duplicates_and_changes(self) -> None:
        owner = "owner"
        with patch.object(mac, "workflow_scope_supported", return_value=True), \
             patch.object(mac, "gh_token", return_value="token"), \
             patch.object(mac, "api_request", return_value={}), \
             patch.object(mac, "canonical_owner", return_value=owner), \
             patch.object(mac, "validate_pr", return_value=("b" * 40, "c" * 40)), \
             patch.object(mac, "base_is_merged", return_value=True), \
             patch.object(mac, "workflow_digest", return_value=self.workflow), \
             patch.object(time, "time", return_value=self.now), \
             patch.object(mac, "read_comments_api") as read:
            read.side_effect = [[self.comment], [self.comment]]
            self.assertTrue(proof.verify_from_api("owner/repo", 3, "b" * 40, "c" * 40))
            read.side_effect = [[self.comment, self.comment], [self.comment, self.comment]]
            self.assertFalse(proof.verify_from_api("owner/repo", 3, "b" * 40, "c" * 40))
            read.side_effect = [[self.comment], []]
            self.assertFalse(proof.verify_from_api("owner/repo", 3, "b" * 40, "c" * 40))

    def test_expired_local_proof_requires_new_ci_measurement(self) -> None:
        step = {"name": "Report local HTML performance evidence", "conclusion": "success"}
        job: dict[str, object] = {"name": "Native paired HTML time and RSS nonregression", "steps": [step]}
        with self.assertRaisesRegex(ValueError, "rerun the required CI job"):
            proof.require_fresh_measurement_if_local_expired([job])
        step["conclusion"] = "skipped"
        proof.require_fresh_measurement_if_local_expired([job])

    def test_paired_workflow_falls_back_when_local_evidence_is_missing(self) -> None:
        with native_coverage_import_path() as shared_release:
            import workflow_contract_layout as layout
            require_native_coverage_module(shared_release, layout)
        self.assertTrue(contract.owner_workflow_supported())
        workflow = contract.OWNER_WORKFLOW.read_text(encoding="utf8")
        lookup = layout.workflow_job(workflow, "verify-performance")
        self.assertIn("runs-on: ubuntu-latest", lookup)
        self.assertIn("uses: ./.github/actions/html-performance-setup", lookup)
        self.assertIn("lookup: 'true'", lookup)
        self.assertIn("steps.policy.outputs.reuse == 'true'", lookup)
        paired = layout.workflow_job(workflow, "paired-performance")
        self.assertNotIn('--verify-merged-head "$GITHUB_SHA"', paired)
        accepted = "needs.verify-performance.result == 'success' && needs.verify-performance.outputs.reuse == 'true'"
        self.assertIn("runs-on: ${{ " + accepted + " && 'ubuntu-latest' || 'xcode-27' }}", paired)
        fallback = "needs.verify-performance.result != 'success' || needs.verify-performance.outputs.reuse != 'true'"
        steps = layout.workflow_steps(paired)
        self.assertEqual(steps[-3]["name"], "Checkout exact measurement source")
        self.assertEqual(steps[-3]["if"], "&measure " + fallback)
        self.assertEqual(steps[-2]["if"], "*measure")
        self.assertEqual(steps[-1]["if"], "*measure")
        self.assertEqual(steps[-1]["name"], "Measure HTML on Apple Silicon")
        self.assertIn("lookup: 'false'", paired)
        self.assertIn("needs: [native, visual-fidelity, paired-performance]", layout.workflow_job(workflow, "preflight"))

    def test_merged_proof_reuses_the_exact_binding_and_host_policy(self) -> None:
        base, head, merge = "b" * 40, "c" * 40, "d" * 40
        binding = 3, base, head
        with (patch.object(mac, "workflow_scope_supported", return_value=True),
              patch.object(mac, "gh_token", return_value="token"),
              patch.object(contract.completed_release, "verified_merged_pr_binding", return_value=binding) as resolved,
              patch.object(proof, "verify_from_api", return_value=True) as verify):
            self.assertTrue(proof.verify_merged_from_api("owner/repo", merge, hosted_macos="26.7.2"))
            verify.assert_called_once_with("owner/repo", 3, base, head, hosted_macos="26.7.2", merge_head=merge,
                                           visual=False)
            self.assertEqual(resolved.call_count, 2)
            self.assertTrue(all(
                call.kwargs == {"workflow_path": gate.OWNER_WORKFLOW_PATH, "base_ref": gate.OWNER_BASE_BRANCH}
                for call in resolved.call_args_list
            ))
            resolved.side_effect = [binding, (4, base, head)]
            self.assertFalse(proof.verify_merged_from_api("owner/repo", merge))
            resolved.side_effect = ValueError("different tree")
            verify.reset_mock()
            self.assertFalse(proof.verify_merged_from_api("owner/repo", merge))
            verify.assert_not_called()

    def test_merged_proof_rejects_a_closed_unmerged_or_different_pull(self) -> None:
        base, head, merge = "b" * 40, "c" * 40, "d" * 40
        repository = {"full_name": "owner/repo"}
        pull = {"number": 3, "state": "closed", "merged": True, "draft": False,
                "merge_commit_sha": merge,
                "base": {"ref": "master", "sha": base, "repo": repository},
                "head": {"ref": "release/v0.4.24", "sha": head, "repo": repository}}
        self.assertEqual(mac.validate_pr(pull, "owner/repo", 3, merge_head=merge), (base, head))
        with self.assertRaises(mac.EvidenceError):
            mac.validate_pr(pull, "owner/repo", 3)
        for change in ({"merged": False}, {"draft": True}, {"merge_commit_sha": head}, {"state": "open"}):
            with self.assertRaises(mac.EvidenceError):
                mac.validate_pr({**pull, **change}, "owner/repo", 3, merge_head=merge)

    def test_api_failure_falls_back(self) -> None:
        with patch.object(mac, "workflow_scope_supported", return_value=True), \
             patch.object(mac, "gh_token", side_effect=OSError("unavailable")):
            self.assertFalse(proof.verify_from_api("owner/repo", 3, "b" * 40, "c" * 40))


if __name__ == "__main__":
    unittest.main()
