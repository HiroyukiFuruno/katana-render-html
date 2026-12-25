from __future__ import annotations

import os
import stat
import tempfile
from pathlib import Path

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_transport import TransportFixture


class BundleModesTest(TransportFixture):
    def test_shared_bundle_writer_keeps_release_bundle_schema(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            source = root / "source.json"
            source.write_text("{}")
            pin: typed_producer.FilePin = {"path": str(source), "sha256": gate.sha256(source)}
            attempts: list[dict[str, typed_producer.FilePin]] = [
                {"expected": pin, "result": pin, "pairManifest": pin}]
            bundle = root / "bundle"
            relative_paths = producer.write_transport_bundle(bundle, "a" * 40, [pin, pin], attempts)
            manifest = gate.Bundle(bundle)
            self.assertEqual(manifest.manifest["schema"], "krr-html-performance-release-bundle-v1")
            self.assertEqual(manifest.manifest["head"], "a" * 40)
            self.assertEqual(manifest.manifest["attempts"], attempts)
            self.assertEqual(len(gate._array(manifest.manifest["files"], "bundle files")), 1)
            self.assertEqual(relative_paths[str(source)], "payload/0/source.json")
            self.assertEqual(manifest.file(pin).read_text(), "{}")

    def test_shared_bundle_writer_preserves_executable_and_private_modes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            executable = root / "candidate"
            private = root / "private.raw"
            executable.write_bytes(b"candidate bytes")
            private.write_bytes(b"private bytes")
            executable.chmod(0o555)
            private.chmod(0o600)
            pins: list[typed_producer.FilePin] = [
                {"path": str(path), "sha256": gate.sha256(path)}
                for path in (executable, private)
            ]
            bundle = root / "bundle"
            relative_paths = producer.write_transport_bundle(bundle, "a" * 40, pins, [])
            transported_executable = bundle / relative_paths[str(executable)]
            transported_private = bundle / relative_paths[str(private)]
            self.assertEqual(stat.S_IMODE(transported_executable.stat().st_mode), 0o555)
            self.assertEqual(stat.S_IMODE(transported_private.stat().st_mode), 0o600)
            if os.name != "nt":
                self.assertTrue(os.access(transported_executable, os.X_OK))
                self.assertFalse(os.access(transported_private, os.X_OK))
            self.assertEqual(gate.sha256(transported_executable), pins[0]["sha256"])
            self.assertEqual(gate.sha256(transported_private), pins[1]["sha256"])

    def test_historical_transport_preserves_logical_pin_and_rejects_changed_payload(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            payload = root / "old-payload"
            payload.write_bytes(b"original")
            logical = str(root / "original-path")
            pin: typed_producer.FilePin = {"path": logical, "sha256": gate.sha256(payload)}
            producer.write_transport_bundle(root / "bundle", "a" * 40, [pin], [],
                                            source_paths={logical: payload})
            self.assertEqual(gate.Bundle(root / "bundle").file(pin).read_bytes(), b"original")
            payload.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                producer.write_transport_bundle(root / "changed", "a" * 40, [pin], [],
                                                source_paths={logical: payload})
