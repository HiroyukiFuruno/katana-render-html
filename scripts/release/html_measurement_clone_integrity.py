from __future__ import annotations

import errno
import platform
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import html_performance_frozen_binary as binary_freeze
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_transport import TransportFixture


class CloneIntegrityTest(TransportFixture):
    @unittest.skipUnless(platform.system() == "Darwin", "macOS clone contract")
    def test_historical_clone_checks_the_source_pin_once(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            payload = root / "old-payload"
            payload.write_bytes(b"original")
            logical = str(root / "original-path")
            checksum = gate.sha256(payload)
            pin: typed_producer.FilePin = {"path": logical, "sha256": checksum}
            with patch("html_production_transport_files._pinned_file", wraps=producer._pinned_file) as check:
                producer.write_transport_bundle(root / "bundle", "a" * 40, [pin], [],
                                                source_paths={logical: payload})
            check.assert_called_once_with(payload, checksum)
            self.assertEqual(gate.Bundle(root / "bundle").file(pin).read_bytes(), b"original")

    @unittest.skipUnless(platform.system() == "Darwin", "macOS clone contract")
    def test_transport_clone_is_independent_and_keeps_source_stamp(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            source = root / "source"
            target = root / "target"
            source.write_bytes(b"original")
            before = source.lstat()
            producer._clone_transport_file(source, target, gate.sha256(source))
            after = source.lstat()
            self.assertEqual(binary_freeze.file_identity(before), binary_freeze.file_identity(after))
            self.assertEqual(before.st_mode, after.st_mode)
            self.assertNotEqual((before.st_dev, before.st_ino), (target.stat().st_dev, target.stat().st_ino))
            target.write_bytes(b"clone changed")
            self.assertEqual(source.read_bytes(), b"original")
            source.write_bytes(b"source changed")
            self.assertEqual(target.read_bytes(), b"clone changed")
            with self.assertRaises(ValueError):
                producer._clone_transport_file(source, target, gate.sha256(source))
            with self.assertRaises(ValueError):
                producer._clone_transport_file(source, source, gate.sha256(source))

    @unittest.skipUnless(platform.system() == "Darwin", "macOS clone contract")
    def test_transport_copy_failure_is_not_suppressed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            source = root / "source"
            target = root / "target"
            source.write_bytes(b"original")
            with patch("reflink_copy.reflink_or_copy",
                       side_effect=OSError(errno.ENOTSUP, "copy unsupported")):
                with self.assertRaises(OSError):
                    producer._clone_transport_file(source, target, gate.sha256(source))
            self.assertFalse(target.exists())

    @unittest.skipUnless(platform.system() == "Darwin", "macOS system-volume transport")
    def test_transport_copies_readonly_system_volume_file_without_changing_source(self) -> None:
        source = Path("/System/Library/CoreServices/SystemVersion.plist").resolve()
        before = source.lstat()
        checksum = gate.sha256(source)
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary).resolve() / "system-version-copy.plist"
            producer._clone_transport_file(source, target, checksum)
            after = source.lstat()
            self.assertEqual(binary_freeze.file_identity(before), binary_freeze.file_identity(after))
            self.assertEqual(before.st_mode, after.st_mode)
            self.assertNotEqual((before.st_dev, before.st_ino),
                                (target.stat().st_dev, target.stat().st_ino))
            self.assertEqual(gate.sha256(target), checksum)
            self.assertEqual(gate.sha256(source), checksum)
            with self.assertRaises(ValueError):
                producer._clone_transport_file(source, target, checksum)
