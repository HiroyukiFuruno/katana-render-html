from __future__ import annotations

import json
import platform
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import html_local_contract as contract
from html_local_contract import mac
import verify_html_performance_evidence as gate
import html_local_receipt as receipt
import html_local_visual as visual
from html_local_test_support import LocalHtmlEvidenceFixture


class LocalHtmlVisualTests(LocalHtmlEvidenceFixture):
    def test_visual_proof_is_v024_owner_exact_and_27_to_26_only(self) -> None:
        visual = self.visual_payload(contract.VISUAL_KIND)
        comment = {**self.comment, "body": contract.MARKER + "\n" + json.dumps(visual)}
        self.assertTrue(receipt.valid(comment, "owner/repo", 3, "b" * 40, "c" * 40,
                                    self.workflow, "owner", self.now, hosted_macos="26.4"))
        self.assertTrue(receipt.valid(comment, "owner/repo", 3, "b" * 40, "c" * 40,
                                    self.workflow, "owner", self.now))
        for host in ("27.1", "25.9", "26.invalid"):
            self.assertFalse(receipt.valid(comment, "owner/repo", 3, "b" * 40, "c" * 40,
                                         self.workflow, "owner", self.now, hosted_macos=host))
        visual["verification_kind"] = "other"
        self.assertFalse(receipt.valid({**comment, "body": contract.MARKER + "\n" + json.dumps(visual)},
                                     "owner/repo", 3, "b" * 40, "c" * 40, self.workflow, "owner", self.now,
                                     hosted_macos="26.4"))

    def test_v025_visual_proof_is_distinct_and_requires_deferred_policy(self) -> None:
        with patch.object(
            subprocess,
            "run",
            return_value=subprocess.CompletedProcess(["bash"], 0, "deferred-to-issue-106\n", ""),
        ) as run:
            self.assertEqual(contract.visual_kind_for_version("0.4.25"), contract.DEFERRED_VISUAL_KIND)
            run.assert_called_once()
        with patch.object(
            subprocess,
            "run",
            return_value=subprocess.CompletedProcess(["bash"], 0, "required\n", ""),
        ):
            with self.assertRaisesRegex(mac.EvidenceError, "deferred HTML performance policy"):
                contract.visual_kind_for_version("0.4.25")
        self.assertNotEqual(contract.visual_scope(self.workflow),
                            contract.visual_scope(self.workflow, contract.DEFERRED_VISUAL_KIND))

    def test_v025_visual_proof_accepts_only_its_distinct_kind_and_scope(self) -> None:
        visual = self.visual_payload(contract.DEFERRED_VISUAL_KIND)
        comment = {**self.comment, "body": contract.MARKER + "\n" + json.dumps(visual)}
        self.assertTrue(receipt.valid(comment, "owner/repo", 3, "b" * 40, "c" * 40,
                                    self.workflow, "owner", self.now, hosted_macos="26.4"))
        visual["scope_sha256"] = contract.visual_scope(self.workflow)
        self.assertFalse(receipt.valid({**comment, "body": contract.MARKER + "\n" + json.dumps(visual)},
                                     "owner/repo", 3, "b" * 40, "c" * 40,
                                     self.workflow, "owner", self.now, hosted_macos="26.4"))

    def test_v026_visual_requires_deferred_policy_and_distinct_scope(self) -> None:
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                ["bash"], 0, "deferred-to-issue-106\n", "")) as run:
            self.assertEqual(contract.visual_kind_for_version("0.4.26"), contract.V026_VISUAL_KIND)
            self.assertEqual(run.call_args.args[0][-1], "0.4.26")
        for mode in ("required", "unknown", ""):
            with self.subTest(mode=mode), patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                    ["bash"], 0, mode, "")):
                with self.assertRaisesRegex(mac.EvidenceError, "deferred HTML performance policy"):
                    contract.visual_kind_for_version("0.4.26")
        scopes = {contract.visual_scope(self.workflow, kind) for kind in contract.VISUAL_KINDS}
        self.assertEqual(len(scopes), 3)
        with self.assertRaises(mac.EvidenceError):
            contract.visual_kind_for_version("0.4.27")

    def test_visual_collector_requires_validated_source_and_fixed_observer(self) -> None:
        source = "a" * 64
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest, plan, receipt = (root / name for name in ("captures.json", "plan.json", "receipt.json"))
            plan.write_text("{}", encoding="utf8")
            context = {"sourceManifest": {"digest": source},
                       "os": {"release": platform.release(), "version": platform.version()}}
            receipt.write_text(json.dumps({"browserExecutableSha256": contract.VISUAL_OBSERVER_SHA256}),
                               encoding="utf8")
            condition = {"chromeReceiptPath": str(receipt), "chromeReceiptSha256": gate.sha256(receipt)}
            manifest.write_text(json.dumps({"producerContext": context, "producerContextAfter": context,
                                           "conditions": [condition] * 84}),
                                encoding="utf8")
            validated = {"schema": "krr-html84-independent-stage90-validation-v1",
                         "acceptance": True, "threshold": 90, "fontIdentityEquivalence": "established",
                         "conditions": [{}] * 84, "manifestSha256": gate.sha256(manifest),
                         "planSha256": gate.sha256(plan)}
            completed = subprocess.CompletedProcess(["bun"], 0, json.dumps(validated))
            with (patch.object(visual, "_current_source_digest", return_value=source) as current_source,
                  patch.object(subprocess, "run", return_value=completed) as check):
                self.assertEqual(visual.validate_visual(manifest, plan)["accepted_conditions"], 84)
                self.assertIn(contract.VISUAL_COMMAND, check.call_args.args[0])
                plan.write_text('{"changed":true}', encoding="utf8")
                with self.assertRaisesRegex(mac.EvidenceError, "did not establish"):
                    visual.validate_visual(manifest, plan)
                receipt.write_text("{}", encoding="utf8")
                with self.assertRaisesRegex(mac.EvidenceError, "receipt SHA differs"):
                    visual.validate_visual(manifest, plan)
                condition["chromeReceiptSha256"] = gate.sha256(receipt)
                manifest.write_text(json.dumps({"producerContext": context, "producerContextAfter": context,
                                                "conditions": [condition] * 84}),
                                    encoding="utf8")
                with self.assertRaisesRegex(mac.EvidenceError, "observer differs"):
                    visual.validate_visual(manifest, plan)
                current_source.return_value = "b" * 64
                with self.assertRaisesRegex(mac.EvidenceError, "source differs"):
                    visual.validate_visual(manifest, plan)


if __name__ == "__main__":
    unittest.main()
