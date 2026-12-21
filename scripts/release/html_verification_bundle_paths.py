from __future__ import annotations

import json
from pathlib import Path

from html_verification_context import gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import json_array_at, json_object


class BundlePathsTest(MeasurementFixture):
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
