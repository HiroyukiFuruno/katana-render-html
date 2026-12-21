"""Historical source materialization preserves the exact selected Git tree."""
from __future__ import annotations

import hashlib
import subprocess
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import patch

import html_performance_reference as reference
import html_performance_source_materialization as materialization
import verify_html_performance_evidence as gate


class HistoricalSourceMaterializationTest(unittest.TestCase):
    def test_initial_split_reference_uses_only_the_fixed_krr_history(self) -> None:
        old = materialization.SPLIT_INITIAL_REFERENCE
        fixed = materialization.SPLIT_KRR_SOURCE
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

        self.assertEqual(materialization._reference_source_anchor(root, old, query), fixed)
        self.assertIn(("merge-base", "--is-ancestor", old, fixed), calls)

    def test_other_nondescendant_sources_keep_the_legacy_ancestry_requirement(self) -> None:
        old = "0" * 40
        root = Path("/fixture")

        def query(_root: Path, args: Sequence[str], _input: bytes | None, _text: bool) -> str:
            self.assertEqual(tuple(args), ("merge-base", "--is-ancestor", old, "HEAD"))
            raise subprocess.CalledProcessError(1, args)

        with self.assertRaises(subprocess.CalledProcessError):
            materialization._reference_source_anchor(root, old, query)

    def test_historical_evidence_uses_the_fixed_split_harness(self) -> None:
        old = materialization.SPLIT_INITIAL_REFERENCE
        fixed = materialization.SPLIT_KRR_SOURCE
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
                patch("html_verify_committed.committed_records", return_value=historical),
                patch.object(gate, "committed_records", return_value={}),
                patch.object(materialization, "_verify_harness") as harness,
                patch.object(materialization, "verify_split_harness_closure") as split,
                patch.object(materialization, "verify_harness_closure") as legacy,
            ):
                self.assertEqual(gate._historical_reference_source(root, before, selected, git_query=query), historical)
                harness.assert_called_once_with(root, old, historical, {}, query, anchor=fixed)
                split.assert_called_once_with(b"historical lock", b"owner lock", lock_pin)
                legacy.assert_not_called()
