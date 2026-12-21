from __future__ import annotations

import json
from unittest.mock import patch

import html_performance_source_reuse_cli as cli
import verify_html_performance_evidence as gate
from html_measurement_reuse_request_fixture import ReuseRequestFixture


class ReuseEligibilityTest(ReuseRequestFixture):
    def test_artifact_eligibility_is_immutable_and_revalidated(self) -> None:
        result = {"measuredHead": "old", "eligibleHead": "new",
                  "reuseKind": "test-source-artifact-equivalence-v1", "binarySha256": "a" * 64}
        with patch.object(gate, "verify_source_reuse", return_value=result):
            cli.create_request(self.request, self.output, self.root)
            stored = json.loads(self.output.read_text())
            self.assertEqual(stored["schema"], cli.ELIGIBILITY_SCHEMA)
            self.assertEqual(stored["result"], result)
            self.assertEqual(cli.verify_reuse_request(self.output, self.root), result)
            stored["result"]["binarySha256"] = "b" * 64
            self.output.write_text(json.dumps(stored))
            with self.assertRaisesRegex(ValueError, "stored eligibility differs"):
                cli.verify_reuse_request(self.output, self.root)
            stored["result"] = None
            self.output.write_text(json.dumps(stored))
            with self.assertRaisesRegex(ValueError, "stored eligibility differs"):
                cli.verify_reuse_request(self.output, self.root)

    def test_program_artifact_eligibility_requires_immutable_revalidation(self) -> None:
        result = {"measuredHead": "old", "eligibleHead": "new",
                  "reuseKind": "program-source-artifact-equivalence-v1", "binarySha256": "a" * 64}
        with patch.object(gate, "verify_source_reuse", return_value=result):
            self.output.write_text(json.dumps(self.request))
            with self.assertRaisesRegex(ValueError, "immutable eligibility is required"):
                cli.verify_reuse_request(self.output, self.root)
        output = self.output.with_name("program-eligibility.json")
        with patch.object(gate, "verify_source_reuse", return_value=result) as verify:
            cli.create_request(self.request, output, self.root)
            self.assertEqual(cli.verify_reuse_request(output, self.root), result)
            verify.return_value = {**result, "binarySha256": "b" * 64}
            with self.assertRaisesRegex(ValueError, "stored eligibility differs"):
                cli.verify_reuse_request(output, self.root)

    def test_binary_bound_kind_preserves_legacy_eligibility_and_requires_revalidation(self) -> None:
        current = {"measuredHead": "old", "eligibleHead": "new",
                   "reuseKind": "binary-bound-product-source-equivalence-v1", "binarySha256": "a" * 64}
        for old_kind in ("test-source-artifact-equivalence-v1",
                         "program-source-artifact-equivalence-v1"):
            old = {**current, "reuseKind": old_kind}
            with patch.object(gate, "verify_source_reuse", return_value=old):
                output = self.output.with_name(old_kind + ".json")
                cli.create_request(self.request, output, self.root)
            before = output.read_bytes()
            with patch.object(gate, "verify_source_reuse", return_value=current):
                self.assertEqual(cli.verify_reuse_request(output, self.root), current)
            self.assertEqual(output.read_bytes(), before)
            with patch.object(gate, "verify_source_reuse", return_value={**current, "binarySha256": "b" * 64}):
                with self.assertRaisesRegex(ValueError, "stored eligibility differs"):
                    cli.verify_reuse_request(output, self.root)
        fresh = self.output.with_name("binary-eligibility.json")
        with patch.object(gate, "verify_source_reuse", return_value=current):
            cli.create_request(self.request, fresh, self.root)
            self.assertEqual(cli.verify_reuse_request(fresh, self.root), current)
            self.output.write_text(json.dumps(self.request))
            with self.assertRaisesRegex(ValueError, "immutable eligibility is required"):
                cli.verify_reuse_request(self.output, self.root)
