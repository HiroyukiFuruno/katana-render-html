from __future__ import annotations

import copy
import sys
from unittest.mock import Mock, patch

import html_performance_memory_evidence as memory_evidence
from html_verification_baseline_fixture import BaselineFixture
from html_verification_context import JsonObject, RetentionReaderModule, gate
from html_verification_memory_fixture import memory_policy_fixture


class MemoryExceptionsTest(BaselineFixture):
    def test_v3_reassesses_authenticated_v2_without_changing_original(self) -> None:
        from html_performance_memory_policy import (
            LEGACY_POLICY_VERSION,
            PREVIOUS_POLICY_VERSION,
        )

        retained = [100.0] * 5 + [110.0] * 20
        expected, _ = memory_policy_fixture(self, retained)
        saved = memory_evidence.evaluate_paired(
            self.report_paths[0], expected, retained, policy_version=LEGACY_POLICY_VERSION,
        )
        self.assertFalse(saved["policyPass"])
        original = copy.deepcopy(saved)
        reader = RetentionReaderModule("html_performance_retention_evidence")
        reader.read_retained_rss = Mock(return_value=retained)
        with patch.dict(sys.modules, {"html_performance_retention_evidence": reader}):
            with self.assertRaisesRegex(ValueError, "paired time/memory regression"):
                gate._require_v2_memory_policy(gate.Bundle(self.bundle), expected,
                    {"memoryPolicy": saved}, self.report_paths[0], non_comparable=False)
            self.assertTrue(gate._require_v2_memory_policy(
                gate.Bundle(self.bundle), expected, {"memoryPolicy": saved}, self.report_paths[0],
                non_comparable=False, policy_version=PREVIOUS_POLICY_VERSION,
            ))
            for version in ("", "unknown"):
                with self.subTest(version=version), self.assertRaisesRegex(ValueError, "unsupported memory policy version"):
                    gate._require_v2_memory_policy(
                        gate.Bundle(self.bundle), expected, {"memoryPolicy": saved}, self.report_paths[0],
                        non_comparable=False, policy_version=version,
                    )
            tampered = {**saved, "policyPass": True}
            with self.assertRaisesRegex(ValueError, "saved memory policy differs"):
                gate._require_v2_memory_policy(
                    gate.Bundle(self.bundle), expected, {"memoryPolicy": tampered}, self.report_paths[0],
                    non_comparable=False, policy_version=PREVIOUS_POLICY_VERSION,
                )
        self.assertEqual(saved, original)

    def test_v2_noncomparable_retains_v1_failure_and_requires_retention(self) -> None:
        _, expected, _, _, failure = self._noncomparable_baseline_fixture("memory-v2")
        identity = gate._object(expected["catalogCondition"], "catalog")
        evidence = gate._object(expected["operationEvidenceRef"], "operation evidence")
        expected["memoryRetentionRef"] = {"path": "/retention", "sha256": "a" * 64}
        paths = [path for path in self.report_paths[0] if path.name.startswith("candidate-")]
        for path in paths:
            report = gate.read_json(path)
            report.update(condition_id=identity["condition_id"], case_id=identity["case_id"],
                          state=identity["state"], operation_kind=identity["operation_kind"],
                          operation_evidence_ref=evidence, catalog_condition=identity)
            for sample in gate._objects(report["samples"], "samples"):
                sample["catalog_condition"] = {
                    "profile": "catalog-plan84", "condition_id": identity["condition_id"],
                    "case_id": identity["case_id"], "state": identity["state"],
                    "operation_kind": identity["operation_kind"],
                    "operation_evidence_sha256": evidence["sha256"],
                }
            def apply_report(value: JsonObject, report: JsonObject = report) -> None:
                value.update(report)

            self.mutate_report(path, apply_report)
        expected["reportPins"] = gate.read_json(self.expected_paths[0])["reportPins"]
        baseline_failure = copy.deepcopy(failure)
        for retained, accepted in (([100.0] * 25, True),
                                   ([100.0 + index for index in range(25)], False)):
            policy = memory_evidence.evaluate_candidate_only(paths, expected, retained)
            self.assertFalse(policy["policyPass"])
            reader = RetentionReaderModule("html_performance_retention_evidence")
            reader.read_retained_rss = Mock(return_value=retained)
            with patch.dict(sys.modules, {"html_performance_retention_evidence": reader}):
                if accepted:
                    self.assertTrue(gate._require_v2_memory_policy(
                        gate.Bundle(self.bundle), expected, {"memoryPolicy": policy}, paths,
                        non_comparable=True,
                    ))
                else:
                    with self.assertRaisesRegex(ValueError, "candidate retained memory regression"):
                        gate._require_v2_memory_policy(
                            gate.Bundle(self.bundle), expected, {"memoryPolicy": policy}, paths,
                            non_comparable=True,
                        )
        self.assertEqual(failure, baseline_failure)
