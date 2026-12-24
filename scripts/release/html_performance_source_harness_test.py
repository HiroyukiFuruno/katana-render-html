"""Check the historical harness transition and both lock sources."""
from __future__ import annotations

import hashlib
import subprocess
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import patch

import html_performance_reference as reference
import html_performance_source_harness as source_harness
import html_verify_committed as committed
import verify_html_performance_evidence as gate


class HistoricalSourceMaterializationTest(unittest.TestCase):
    def test_initial_split_reference_uses_only_the_fixed_krr_history(self) -> None:
        old = source_harness.SPLIT_INITIAL_REFERENCE
        fixed = source_harness.SPLIT_KRR_SOURCE
        root = Path("/fixture")
        calls: list[tuple[str, ...]] = []

        def query(_root: Path, args: Sequence[str], _input: bytes | None, _text: bool) -> str:
            call = tuple(args)
            calls.append(call)
            if call == ("merge-base", "--is-ancestor", old, "HEAD"):
                raise subprocess.CalledProcessError(1, args)
            if call == ("show", "HEAD:Cargo.toml"):
                return '[package]\nname = "katana-render-html"\n'
            if call == ("rev-parse", "--verify", fixed + "^{commit}"):
                return fixed
            if call == ("merge-base", "--is-ancestor", old, fixed):
                return ""
            raise ValueError("unexpected Git query")

        self.assertEqual(source_harness._reference_source_anchor(root, old, query), fixed)
        self.assertIn(("merge-base", "--is-ancestor", old, fixed), calls)

    def test_other_nondescendant_sources_keep_the_legacy_ancestry_requirement(self) -> None:
        old = "0" * 40
        root = Path("/fixture")

        def query(_root: Path, args: Sequence[str], _input: bytes | None, _text: bool) -> str:
            self.assertEqual(tuple(args), ("merge-base", "--is-ancestor", old, "HEAD"))
            raise subprocess.CalledProcessError(1, args)

        with self.assertRaises(subprocess.CalledProcessError):
            source_harness._reference_source_anchor(root, old, query)

    def test_historical_evidence_uses_the_fixed_split_harness(self) -> None:
        old = source_harness.SPLIT_INITIAL_REFERENCE
        fixed = source_harness.SPLIT_KRR_SOURCE
        lock = gate.HARNESS_ROOT + "Cargo.lock"
        lock_pin = hashlib.sha256(b"historical lock").hexdigest()
        selected = reference.ActiveReference("record", old, "b" * 64, "c" * 64,
                                             {"lockSha256": lock_pin})
        historical: gate.SourceRecords = {lock: (lock_pin, len(b"historical lock"))}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            lock_path = root / lock
            lock_path.parent.mkdir(parents=True)
            lock_path.write_bytes(b"owner lock")
            origin = Path("/producer")
            before: gate.JsonObject = {
                "schema": "krr-native-build-source-inventory-v1",
                "sourceManifestSchema": "krr-native-build-source-manifest-v1",
                "head": old, "root": str(origin), "trackedPaths": [str(origin / lock)],
                "files": [{"path": str(origin / lock), "sha256": lock_pin, "size": len(b"historical lock")}],
                "untrackedPaths": [], "missingTrackedPaths": [],
            }
            def query(_root: Path, args: Sequence[str], _input: bytes | None, _text: bool) -> str:
                call = tuple(args)
                if call == ("merge-base", "--is-ancestor", old, "HEAD"):
                    raise subprocess.CalledProcessError(1, args)
                if call == ("show", "HEAD:Cargo.toml"):
                    return '[package]\nname = "katana-render-html"\n'
                if call == ("rev-parse", "--verify", old + "^{commit}"):
                    return old
                if call == ("rev-parse", "--verify", fixed + "^{commit}"):
                    return fixed
                if call == ("merge-base", "--is-ancestor", old, fixed):
                    return ""
                if call == ("show", old + ":" + lock):
                    return "historical lock"
                raise ValueError("unexpected Git query")
            with (
                patch.object(committed, "committed_records", return_value=historical),
                patch.object(gate, "committed_records", return_value={}),
                patch.object(source_harness, "_verify_harness") as harness,
                patch.object(source_harness, "verify_split_harness_closure") as split,
                patch.object(source_harness, "committed_product_lock", return_value=b"product") as product,
                patch.object(source_harness, "verify_harness_closure") as legacy,
            ):
                self.assertEqual(gate._historical_reference_source(root, before, selected, git_query=query), historical)
                harness.assert_called_once_with(root, old, historical, {}, query, anchor=fixed)
                product.assert_called_once_with(root)
                split.assert_called_once_with(b"historical lock", b"owner lock", lock_pin, product_lock=b"product")
                legacy.assert_not_called()

    def test_harness_modes_require_shared_identity_and_regular_additions(self) -> None:
        main = gate.HARNESS_ROOT + "src/main.rs"
        added = gate.HARNESS_ROOT + "src/rss.rs"
        old = {main: ("a" * 64, 1)}
        current = {**old, added: ("b" * 64, 1)}
        root = Path("/fixture")
        old_rows = [(main, "a" * 40, 0o644)]
        for mode_main, mode_added, valid in ((0o644, 0o644, True),
                                              (0o755, 0o644, False),
                                              (0o644, 0o755, False)):
            with self.subTest(mode_main=mode_main, mode_added=mode_added):
                rows = [(main, "a" * 40, mode_main), (added, "b" * 40, mode_added)]
                with patch.object(source_harness, "_tree", side_effect=[old_rows, rows]), \
                     patch.object(source_harness, "verify_harness_sources") as verify:
                    if valid:
                        source_harness._verify_harness(root, "old", old, current, None)
                        verify.assert_called_once()
                    else:
                        with self.assertRaisesRegex(ValueError, "harness mode differs"):
                            source_harness._verify_harness(root, "old", old, current, None)
                        verify.assert_not_called()
