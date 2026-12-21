from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import patch

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_transport import TransportFixture


class BundleAtomicityTest(TransportFixture):
    def test_staged_transport_publishes_only_a_complete_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            source = root / "original.raw"
            source.write_bytes(b"original process evidence")
            pin: typed_producer.FilePin = {"path": str(source), "sha256": gate.sha256(source)}
            staging = root / "staging"
            staging.mkdir()
            bundle = root / "bundle"
            with patch("html_production_transport_files.write", side_effect=OSError("manifest write failed")):
                with self.assertRaisesRegex(OSError, "manifest write failed"):
                    producer.write_transport_bundle(bundle, "a" * 40, [pin], [], staging=staging)
            self.assertFalse(bundle.exists())
            self.assertEqual(list(staging.iterdir()), [])
            producer.write_transport_bundle(bundle, "a" * 40, [pin], [], staging=staging)
            self.assertEqual(gate.Bundle(bundle).file(pin).read_bytes(), source.read_bytes())
            self.assertEqual(list(staging.iterdir()), [])
            with self.assertRaises(FileExistsError):
                producer.write_transport_bundle(bundle, "a" * 40, [pin], [], staging=staging)
            self.assertEqual(gate.Bundle(bundle).file(pin).read_bytes(), source.read_bytes())

    def test_incomplete_bundle_is_removed_and_source_is_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            source = root / "source.raw"
            source.write_bytes(b"original process evidence")
            pin: typed_producer.FilePin = {"path": str(source), "sha256": gate.sha256(source)}
            bundle = root / "bundle"
            with patch("html_production_transport_files.write", side_effect=OSError("manifest write failed")):
                with self.assertRaisesRegex(OSError, "manifest write failed"):
                    producer.write_transport_bundle(bundle, "a" * 40, [pin], [])
            self.assertFalse(bundle.exists())
            self.assertEqual(source.read_bytes(), b"original process evidence")

            bundle.mkdir()
            existing = bundle / "existing"
            existing.touch()
            with self.assertRaises(FileExistsError):
                producer.write_transport_bundle(bundle, "a" * 40, [pin], [])
            self.assertTrue(existing.is_file())
