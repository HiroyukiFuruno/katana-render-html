from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import verify_html_performance_evidence as gate


class RetainedFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.history = self.root / "docs/performance/html-performance-history.json"
        self.history.parent.mkdir(parents=True)
        self.mark("a" * 64)
        self.namespace = self.root / "tmp/html-performance-retained"

    def mark(self, checksum: str) -> None:
        self.history.write_text(json.dumps({
            "activeReferenceRecordId": "reviewed",
            "records": [{"id": "reviewed", "bundleManifestSha256": checksum}],
        }))

    def seal(self, output: Path, head: str) -> str:
        manifest = output / "bundle/bundle.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text(json.dumps({"head": head, "schema": "krr-html-performance-release-bundle-v1",
                                        "attempts": [{"condition": "condition"}], "files": []}))
        checksum = gate.sha256(manifest)
        (output / "batch-receipt.json").write_text(json.dumps({
            "schema": "krr-html-performance-batch-receipt-v2",
            "status": "closed",
            "completeConditionIds": ["condition"],
            "bundle": {"path": str(manifest), "sha256": checksum},
        }))
        return checksum
