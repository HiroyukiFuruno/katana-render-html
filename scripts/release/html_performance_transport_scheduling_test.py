"""並列の証跡コピーが公開順序と失敗時の回収を守ることを検査する。"""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event, get_ident
from unittest.mock import patch

import html_production_transport_files as transport
from html_production_pins import FilePin
from html_verify_bundle import Bundle
from html_verify_guard import sha256


class TransportSchedulingTest(unittest.TestCase):
    def setUp(self) -> None:
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.bundle = self.root / "bundle"
        self.staging = self.root / "staging"
        self.staging.mkdir()
        self.refs: list[FilePin] = []
        for name, size in (("a", 2**20 + 1), ("b", 64), ("c", 2**20 + 2)):
            path = self.root / name
            path.write_bytes(name.encode() * size)
            self.refs.append({"path": str(path), "sha256": sha256(path)})

    def test_parallel_copies_finish_before_the_ordered_manifest(self) -> None:
        rendezvous = Barrier(2, timeout=5)
        second_finished = Event()
        threads: dict[str, int] = {}

        def transfer(source: Path, target: Path, checksum: str) -> None:
            threads[source.name] = get_ident()
            if source.name != "b":
                rendezvous.wait()
            if source.name == "a":
                self.assertTrue(second_finished.wait(timeout=5))
            self.assertFalse(self.bundle.exists())
            self.assertFalse((self.staging / "bundle/bundle.json").exists())
            shutil.copyfile(source, target)
            self.assertEqual(sha256(target), checksum)
            if source.name == "c":
                second_finished.set()

        with (patch.object(transport.platform, "system", return_value="Darwin"),
              patch.object(transport.os, "process_cpu_count", return_value=6),
              patch.object(transport, "_clone_transport_file", side_effect=transfer)):
            index = transport.write_transport_bundle(self.bundle, "a" * 40, self.refs, [], staging=self.staging)
        self.assertEqual(threads["b"], get_ident())
        self.assertNotEqual(threads["a"], threads["c"])
        self.assertEqual(list(index), [pin["path"] for pin in self.refs])
        self.assertEqual(list(Bundle(self.bundle).files), list(index))
        self.assertEqual(list(self.staging.iterdir()), [])

    def test_worker_error_reclaims_only_after_other_writes_finish(self) -> None:
        rendezvous = Barrier(2, timeout=5)
        failed = Event()
        finished = Event()

        def transfer(source: Path, target: Path, checksum: str) -> None:
            if source.name != "b":
                rendezvous.wait()
            if source.name == "a":
                failed.set()
                raise OSError("copy refused")
            if source.name == "c":
                self.assertTrue(failed.wait(timeout=5))
            shutil.copyfile(source, target)
            if source.name == "c":
                finished.set()

        with (patch.object(transport.platform, "system", return_value="Darwin"),
              patch.object(transport.os, "process_cpu_count", return_value=6),
              patch.object(transport, "_clone_transport_file", side_effect=transfer)):
            with self.assertRaisesRegex(OSError, "copy refused"):
                transport.write_transport_bundle(self.bundle, "a" * 40, self.refs, [], staging=self.staging)
        self.assertTrue(finished.is_set())
        self.assertFalse(self.bundle.exists())
        self.assertEqual(list(self.staging.iterdir()), [])
        for pin in self.refs:
            self.assertEqual(sha256(Path(pin["path"])), pin["sha256"])
