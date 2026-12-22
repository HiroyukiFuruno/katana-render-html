from __future__ import annotations

import json
import unittest

import html_local_contract as contract
from html_local_test_support import LocalHtmlEvidenceFixture


class LocalHtmlContractTests(LocalHtmlEvidenceFixture):
    def test_reuse_owner_projection_requires_kind_head_and_digest(self) -> None:
        payload = {**self.payload, "command": contract.REUSE_COMMAND,
                   "verification_kind": "test-source-artifact-equivalence-v1",
                   "measured_head": "d" * 40, "eligibility_sha256": "e" * 64}
        comment = {**self.comment, "body": contract.MARKER + "\n" + json.dumps(payload)}
        self.assertTrue(self.accepted(comment))
        program_payload = {**payload, "verification_kind": "program-source-artifact-equivalence-v1"}
        program_comment = {**self.comment, "body": contract.MARKER + "\n" + json.dumps(program_payload)}
        self.assertTrue(self.accepted(program_comment))
        program_payload["verification_kind"] = "binary-bound-product-source-equivalence-v1"
        program_comment["body"] = contract.MARKER + "\n" + json.dumps(program_payload)
        self.assertTrue(self.accepted(program_comment))
        program_payload["verification_kind"] = "unknown-artifact-equivalence-v1"
        program_comment["body"] = contract.MARKER + "\n" + json.dumps(program_payload)
        self.assertFalse(self.accepted(program_comment))
        for key in ("verification_kind", "measured_head", "eligibility_sha256"):
            altered = dict(payload)
            altered.pop(key)
            comment = {**self.comment, "body": contract.MARKER + "\n" + json.dumps(altered)}
            self.assertFalse(self.accepted(comment))


if __name__ == "__main__":
    unittest.main()
