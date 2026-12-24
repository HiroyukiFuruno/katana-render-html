"""Check the runner boundary and reject incomplete or changed verification procedures."""
from __future__ import annotations

import json
import platform
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import html_local_contract as contract
import html_local_receipt as receipt
import local_html_performance_evidence as proof
from html_local_test_support import LocalHtmlEvidenceFixture


class RunnerLookupTests(LocalHtmlEvidenceFixture):
    def test_linux_lookup_requires_formal_evidence_from_the_target_macos(self) -> None:
        args = ("owner/repo", 3, "b" * 40, "c" * 40)
        with (patch.object(platform, "system", return_value="Linux"),
              patch.object(proof, "verify_from_api", return_value=True) as verify):
            self.assertFalse(proof.verify_for_runner(*args, visual=True))
            verify.assert_not_called()
            self.assertTrue(proof.verify_for_runner(*args, visual=False))
            verify.assert_called_once_with(*args, target_major=27)
        with (patch.object(platform, "system", return_value="Windows"),
              patch.object(proof, "verify_from_api") as verify):
            self.assertFalse(proof.verify_for_runner(*args, visual=False))
            verify.assert_not_called()

    def test_only_complete_performance_evidence_from_macos_27_is_accepted(self) -> None:
        def accepted(payload: dict[str, object]) -> bool:
            comment = {**self.comment, "body": contract.MARKER + "\n" + json.dumps(payload)}
            return receipt.valid(comment, "owner/repo", 3, "b" * 40, "c" * 40, self.workflow, "owner",
                                 self.now, target_major=27)

        self.assertTrue(accepted(self.payload))
        for key, value in (("os_version", "26.7"), ("os_version", "28.1"), ("os_version", "27.1-extra"),
                           ("platform", "linux-x64"), ("candidate_conditions", 83), ("checks", 1679),
                           ("formal_pass", False)):
            self.assertFalse(accepted({**self.payload, key: value}), key)
        for kind in contract.VISUAL_KINDS:
            self.assertFalse(accepted(self.visual_payload(kind)))

    def test_every_referenced_action_and_workflow_must_match(self) -> None:
        original = contract.OWNER_ROOT
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            workflow = root / contract.OWNER_WORKFLOW.relative_to(original)
            paths = [workflow, *(root / ".github/actions" / name / "action.yml" for name in contract.OWNER_ACTIONS)]
            self.assertEqual(len(paths), 5)
            for path in paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original / path.relative_to(root), path)
            with patch.object(contract, "OWNER_ROOT", root), patch.object(contract, "OWNER_WORKFLOW", workflow):
                self.assertTrue(contract.owner_workflow_supported())
                for path in paths:
                    data = path.read_bytes()
                    path.write_bytes(data + b"\n")
                    self.assertFalse(contract.owner_workflow_supported(), path)
                    path.unlink()
                    self.assertFalse(contract.owner_workflow_supported(), path)
                    path.write_bytes(data)
                self.assertTrue(contract.owner_workflow_supported())


if __name__ == "__main__":
    unittest.main()
