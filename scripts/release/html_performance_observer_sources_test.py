"""未承認の実装で既存の観測証跡を作れないことを検査する。"""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import html_performance_host_load_validation as host
from html_performance_observer_sources import observer_paths

_PREVIOUS = "a2490b9cc5402b9409920684fe6abb0e65bf819a569b06515863952b188cc791"
_MEMBER = "scripts/release/html_production_collect_conditions.py"


class ReviewedObserverTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        root = Path(__file__).resolve().parents[2]
        cls.adapters = (host.ADAPTER, host.FREEZE_HELPER, host.SHARED_NATIVE_PROCESS)
        cls.records = host._observer_source_records(root, (*observer_paths(root), *cls.adapters))

    def test_complete_reviewed_program_is_required(self) -> None:
        self.assertEqual(host._method(self.records), "cpu-busy")
        for name in self.records:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "unreviewed"):
                host._method({key: value for key, value in self.records.items() if key != name})

    def test_content_size_and_extra_modules_are_bound(self) -> None:
        digest, size = self.records[_MEMBER]
        for change in (
            {_MEMBER: ("0" * 64, size)},
            {_MEMBER: (digest, size + 1)},
            {"scripts/release/html_verify_extra.py": (digest, size)},
            {"scripts/release/html_production_extra.py": (digest, size)},
        ):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "unreviewed"):
                host._method({**self.records, **change})

    def test_monolithic_program_is_only_valid_with_its_own_sources(self) -> None:
        previous = {name: self.records[name] for name in self.adapters}
        previous[host.PRODUCER] = (_PREVIOUS, 1)
        self.assertEqual(host._method(previous), "cpu-busy")
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            host._method({**previous, _MEMBER: self.records[_MEMBER]})
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            host._method({**previous, host.PRODUCER: self.records[host.PRODUCER]})

    def test_retry_and_probe_must_come_from_the_same_reviewed_program(self) -> None:
        previous = {
            "scripts/release/html_production_quiet_window.py":
                ("6cd2095ada7e78d7db44adc496aa41156574b214d004fb8a45280caf05779d8d", 915),
            "scripts/release/html_production_worker_observation.py":
                ("7b9c0415e1d9eb55c9b55cc3cce55e592dc28fdbdcea8a17bccbe59c29fda365", 6067),
        }
        for name, record in previous.items():
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "unreviewed"):
                host._method({**self.records, name: record})

    def test_aliased_files_and_source_directory_are_rejected(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source_tree = Path(__file__).resolve().parents[2]
            (root / "scripts").mkdir()
            release = root / "scripts/release"
            release.symlink_to(source_tree / "scripts/release", target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "directory differs"):
                host.require_html_owner_cpu_observer_sources(root)
            release.unlink()
            release.mkdir()
            (root / _MEMBER).symlink_to(source_tree / _MEMBER)
            self.assertIn(_MEMBER, observer_paths(root))
            with self.assertRaisesRegex(ValueError, "canonical regular file"):
                host._observer_source_records(root, (_MEMBER,))
