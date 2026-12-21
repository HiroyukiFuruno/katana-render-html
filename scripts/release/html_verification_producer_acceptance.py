from __future__ import annotations

import json

import html_performance_remote_evidence as remote_evidence
from html_verification_acquisition_fixture import AcquisitionFixture
from html_verification_context import JsonObject, gate


class ProducerAcceptanceTest(AcquisitionFixture):
    def test_producer_receipt_requires_bound_head_role_scope_and_manifest(self) -> None:
        directory = self.fixture.root.parent / "receipt-fixture"
        directory.mkdir()
        manifest = directory / "bundle.json"
        manifest.write_text(json.dumps({"schema": "krr-html-performance-release-bundle-v1",
                                        "head": self.fixture.head, "files": [], "attempts": [{}] * 84}))
        result: JsonObject = {"head": self.fixture.head, "conditions": 84, "candidateConditions": 84,
                              "checks": 1680, "performanceNonregression": True,
                              "htmlStage90": {"acceptance": True, "fontIdentityEquivalence": "established"}}
        receipt: JsonObject = {"schema": "krr-html-performance-producer-verification-v1",
                               "role": "producer-formal-verification", "head": self.fixture.head,
                               "bundleManifestSha256": gate.sha256(manifest), "result": result}
        path = directory / "producer-verification.json"
        path.write_text(json.dumps(receipt))
        self.assertEqual(remote_evidence.validate_producer_verification_receipt(directory, self.fixture.head), result)
        for field, value in (("role", "other"), ("head", "b" * 40), ("bundleManifestSha256", "0" * 64)):
            with self.subTest(field=field):
                changed = dict(receipt)
                changed[field] = value
                path.write_text(json.dumps(changed))
                with self.assertRaises(ValueError):
                    remote_evidence.validate_producer_verification_receipt(directory, self.fixture.head)
        path.write_text(json.dumps(receipt))
        manifest.write_text(manifest.read_text() + " ")
        with self.assertRaisesRegex(ValueError, "receipt identity differs"):
            remote_evidence.validate_producer_verification_receipt(directory, self.fixture.head)
