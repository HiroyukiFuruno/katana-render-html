from __future__ import annotations

from unittest.mock import patch

import html_performance_source_reuse_cli as cli
import verify_html_performance_evidence as gate
from html_measurement_reuse_request_fixture import ReuseRequestFixture


class ReuseReassessmentTest(ReuseRequestFixture):
    def test_v3_reassessment_keeps_original_eligibility_unchanged(self) -> None:
        original = {"measuredHead": "old", "eligibleHead": "new",
                    "reuseKind": "test-source-artifact-equivalence-v1"}
        reassessed = {**original, "measuredResult": {"memoryPolicyVersion": "html-memory-v3"}}
        with patch.object(gate, "verify_source_reuse", return_value=original):
            cli.create_request(self.request, self.output, self.root)
        before = self.output.read_bytes()
        with patch.object(gate, "verify_source_reuse", side_effect=[original, reassessed]) as verify:
            self.assertEqual(cli.verify_reuse_request(
                self.output, self.root, memory_policy_version="html-memory-v3"), reassessed)
        self.assertEqual(self.output.read_bytes(), before)
        self.assertNotIn("memory_policy_version", verify.call_args_list[0].kwargs)
        self.assertEqual(verify.call_args_list[1].kwargs["memory_policy_version"], "html-memory-v3")

    def test_v3_eligibility_is_reauthenticated_using_its_own_version(self) -> None:
        result = {"measuredHead": "old", "eligibleHead": "new",
                  "reuseKind": "test-source-artifact-equivalence-v1",
                  "measuredResult": {"memoryPolicyVersion": "html-memory-v3"}}
        with patch.object(gate, "verify_source_reuse", return_value=result):
            cli.create_request(self.request, self.output, self.root, memory_policy_version="html-memory-v3")
        with patch.object(gate, "verify_source_reuse", return_value=result) as verify:
            self.assertEqual(cli.verify_reuse_request(self.output, self.root), result)
        self.assertEqual(verify.call_args.kwargs["memory_policy_version"], "html-memory-v3")


    def test_v4_reassessment_revalidates_original_v3_first(self) -> None:
        original = {"measuredHead": "old", "eligibleHead": "new",
                    "reuseKind": "test-source-artifact-equivalence-v1",
                    "measuredResult": {"memoryPolicyVersion": "html-memory-v3"}}
        reassessed = {**original, "measuredResult": {"memoryPolicyVersion": "html-memory-v4"}}
        with patch.object(gate, "verify_source_reuse", return_value=original):
            cli.create_request(self.request, self.output, self.root, memory_policy_version="html-memory-v3")
        before = self.output.read_bytes()
        with patch.object(gate, "verify_source_reuse", side_effect=[original, reassessed]) as verify:
            self.assertEqual(cli.verify_reuse_request(
                self.output, self.root, memory_policy_version="html-memory-v4"), reassessed)
        self.assertEqual(self.output.read_bytes(), before)
        self.assertEqual(verify.call_args_list[0].kwargs["memory_policy_version"], "html-memory-v3")
        self.assertEqual(verify.call_args_list[1].kwargs["memory_policy_version"], "html-memory-v4")

    def test_v5_reassessment_revalidates_original_v4_first(self) -> None:
        original = {"measuredHead": "old", "eligibleHead": "new",
                    "reuseKind": "test-source-artifact-equivalence-v1",
                    "measuredResult": {"memoryPolicyVersion": "html-memory-v4"}}
        reassessed = {**original, "measuredResult": {"memoryPolicyVersion": "html-memory-v5"}}
        with patch.object(gate, "verify_source_reuse", return_value=original):
            cli.create_request(self.request, self.output, self.root, memory_policy_version="html-memory-v5")
        before = self.output.read_bytes()
        with patch.object(gate, "verify_source_reuse", side_effect=[original, reassessed]) as verify:
            self.assertEqual(cli.verify_reuse_request(
                self.output, self.root, memory_policy_version="html-memory-v5"), reassessed)
        self.assertEqual(self.output.read_bytes(), before)
        self.assertEqual(verify.call_args_list[0].kwargs["memory_policy_version"], "html-memory-v4")
        self.assertEqual(verify.call_args_list[1].kwargs["memory_policy_version"], "html-memory-v5")

    def test_same_policy_reuses_one_validation_and_different_policy_reuses_query(self) -> None:
        v3 = {"measuredHead": "old", "eligibleHead": "new",
              "reuseKind": "binary-bound-product-source-equivalence-v1",
              "measuredResult": {"memoryPolicyVersion": "html-memory-v3"}}
        v4 = {**v3, "measuredResult": {"memoryPolicyVersion": "html-memory-v4"}}
        with patch.object(gate, "verify_source_reuse", return_value=v3):
            cli.create_request(self.request, self.output, self.root, memory_policy_version="html-memory-v3")
        with patch.object(gate, "verify_source_reuse", return_value=v3) as verify:
            self.assertEqual(cli.verify_reuse_request(
                self.output, self.root, memory_policy_version="html-memory-v3"), v3)
            self.assertEqual(verify.call_count, 1)
            self.assertTrue(callable(verify.call_args.kwargs["git_query"]))
        with patch.object(gate, "verify_source_reuse", side_effect=[v3, v4]) as verify:
            self.assertEqual(cli.verify_reuse_request(
                self.output, self.root, memory_policy_version="html-memory-v4"), v4)
            self.assertEqual(verify.call_count, 2)
            self.assertIs(verify.call_args_list[0].kwargs["git_query"],
                          verify.call_args_list[1].kwargs["git_query"])
        output_v4 = self.output.with_name("v4.json")
        with patch.object(gate, "verify_source_reuse", return_value=v4):
            cli.create_request(self.request, output_v4, self.root, memory_policy_version="html-memory-v4")
        with patch.object(gate, "verify_source_reuse", return_value=v4) as verify:
            self.assertEqual(cli.verify_reuse_request(
                output_v4, self.root, memory_policy_version="html-memory-v4"), v4)
            self.assertEqual(verify.call_count, 1)
