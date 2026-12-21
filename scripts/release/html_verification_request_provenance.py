from __future__ import annotations

import tempfile
from pathlib import Path

from html_verification_context import JsonObject, gate
from html_verification_pointer_fixture import PointerFixture


class RequestProvenanceTest(PointerFixture):
    def test_provenance_files_are_bound_and_tampering_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "resource.bin"
            path.write_bytes(b"verified")
            checksum = gate.sha256(path)
            report: JsonObject = {
                "resourceProvenance": {
                    "inventoryComplete": True,
                    "requests": [{"bodyPath": str(path), "bytesSha256": checksum}],
                },
                "fontProvenance": [{
                    "fileBytesVerified": True,
                    "filePath": str(path),
                    "fileSha256": checksum,
                }],
            }
            self.assertEqual(gate.provenance_file_refs(report), [
                {"path": str(path), "sha256": checksum},
            ])
            path.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "provenance input file differs"):
                gate.provenance_file_refs(report)

    def test_remote_provenance_requires_matching_transported_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            payload = Path(temporary) / "font"
            payload.write_bytes(b"verified")
            checksum = gate.sha256(payload)
            report: JsonObject = {"fontProvenance": [{"fileBytesVerified": True,
                                   "filePath": "/original-host/font", "fileSha256": checksum}]}
            with self.assertRaisesRegex(ValueError, "provenance input file differs"):
                gate.provenance_file_refs(report)
            def resolve(pin: JsonObject) -> Path:
                self.assertEqual(pin, {"path": "/original-host/font", "sha256": checksum})
                return payload
            self.assertEqual(gate.provenance_file_refs(report, file_resolver=resolve),
                             [{"path": "/original-host/font", "sha256": checksum}])
            payload.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "provenance input file differs"):
                gate.provenance_file_refs(report, file_resolver=resolve)
