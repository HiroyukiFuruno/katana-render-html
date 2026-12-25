from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import patch

import html_verify_bundle
from html_verification_context import gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import json_array_at, json_object


class BundlePathsTest(MeasurementFixture):
    def test_bundle_reuses_unchanged_digest_and_rejects_bytes_changed_under_the_same_mtime(self) -> None:
        bundle = gate.Bundle(self.bundle)
        row = json_object(json_array_at(self.transport, "files")[0])
        with patch.object(html_verify_bundle, "sha256", wraps=html_verify_bundle.sha256) as hash_payload:
            reference = bundle.relative_reference(row["relativePath"], row["sha256"])
            payload = bundle.file(reference)
            self.assertEqual(bundle.file(reference), payload)
            hash_payload.assert_not_called()

            data = payload.read_bytes()
            old = payload.stat()
            payload.write_bytes(bytes([data[0] ^ 1]) + data[1:])
            os.utime(payload, ns=(old.st_atime_ns, old.st_mtime_ns))
            self.assertEqual(payload.stat().st_mtime_ns, old.st_mtime_ns)
            self.assertEqual(payload.stat().st_size, old.st_size)
            with self.assertRaisesRegex(ValueError, "original pin mismatch"):
                bundle.file(reference)
            hash_payload.assert_called_once_with(payload)

    def test_bundle_relative_build_artifact_pin_requires_matching_transport_sha(self) -> None:
        bundle = gate.Bundle(self.bundle)
        row = json_object(json_array_at(self.transport, "files")[0])
        reference = bundle.relative_reference(row["relativePath"], row["sha256"])
        self.assertEqual(bundle.file(reference).read_bytes(),
                         (self.bundle / str(row["relativePath"])).read_bytes())
        with self.assertRaisesRegex(ValueError, "bundle-relative file pin mismatch"):
            bundle.relative_reference(row["relativePath"], "0" * 64)

    def test_bundle_original_path_rejects_relative_and_duplicate_logical_paths(self) -> None:
        def invalid_bundle(original_paths: list[str]) -> Path:
            directory = self.root / "invalid-original-paths"
            rows = []
            for index, original in enumerate(original_paths):
                relative = f"payload/{index}.bin"
                payload = directory / relative
                payload.parent.mkdir(parents=True, exist_ok=True)
                payload.write_bytes(f"payload-{index}".encode())
                rows.append({"originalPath": original, "relativePath": relative,
                             "sha256": gate.sha256(payload)})
            (directory / "bundle.json").write_text(json.dumps({
                "schema": "krr-html-performance-release-bundle-v1", "files": rows,
            }))
            return directory

        with self.assertRaisesRegex(ValueError, "duplicate/nonabsolute original path"):
            gate.Bundle(invalid_bundle(["relative/source.json"]))
        with self.assertRaisesRegex(ValueError, "duplicate/nonabsolute original path"):
            gate.Bundle(invalid_bundle(["/captured/duplicate.json", "/captured/duplicate.json"]))
