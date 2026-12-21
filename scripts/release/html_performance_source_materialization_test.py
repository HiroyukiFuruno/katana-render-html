"""Historical source materialization preserves the exact selected Git tree."""
from __future__ import annotations

import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import patch

import html_performance_source_materialization as materialization
from html_materialization_history import HistoricalSourceMaterializationTest
from html_materialization_proof import MaterializationProofTest
from verify_html_performance_evidence import GitQuery

__all__ = ("HistoricalSourceMaterializationTest", "MaterializationProofTest", "MaterializedTreeTest")


class MaterializedTreeTest(unittest.TestCase):
    def test_rejects_unsupported_tree_entries(self) -> None:
        def entry_query(selected: bytes) -> GitQuery:
            def query(root: Path, args: Sequence[str], input_bytes: bytes | None, text: bool) -> bytes:
                del root, args, input_bytes, text
                return selected
            return query

        for entry in (b"120000 blob " + b"b" * 40 + b"\tlink\0",
                      b"100644 blob " + b"b" * 40 + b"\t../escape\0",
                      b"160000 commit " + b"b" * 40 + b"\tsubmodule\0"):
            with self.subTest(entry=entry):
                with self.assertRaisesRegex(ValueError, "unsupported historical source entry"):
                    materialization._tree(Path("/fixture"), "a" * 40, entry_query(entry))

    def test_materializes_full_tree_and_rejects_mutation(self) -> None:
        revision = "a" * 40
        entries = (("100644", "b" * 40, "nested/source", b"source"),
                   ("100755", "c" * 40, "script", b"script"))

        def query(root: Path, args: Sequence[str], input_bytes: bytes | None,
                  text: bool) -> str | bytes:
            del root
            if tuple(args) == ("status", "--porcelain=v1", "--untracked-files=all") and text:
                return ""
            if tuple(args) == ("merge-base", "--is-ancestor", revision, "HEAD") and text:
                return ""
            if tuple(args) == ("rev-parse", "--verify", revision + "^{commit}") and text:
                return revision
            if tuple(args) == ("ls-tree", "-r", "-z", revision) and not text:
                return b"".join(f"{mode} blob {oid}\t{name}".encode() + b"\0"
                                for mode, oid, name, _ in entries)
            if tuple(args) == ("cat-file", "--batch") and not text:
                if input_bytes != "".join(oid + "\n" for _, oid, _, _ in entries).encode():
                    raise ValueError("unexpected object request")
                return b"".join(f"{oid} blob {len(data)}\n".encode() + data + b"\n"
                                for _, oid, _, data in entries)
            raise ValueError("unexpected Git query")

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            (root / "tmp").mkdir()
            destination = root / "tmp/reference"
            with patch.object(materialization, "_preflight_harness", side_effect=ValueError("harness differs")), \
                 self.assertRaisesRegex(ValueError, "harness differs"):
                materialization.materialize(root, destination, revision, git_query=query)
            self.assertFalse(destination.exists())
            with patch.object(materialization, "_preflight_harness") as preflight:
                records = materialization.materialize(root, destination, revision, git_query=query)
                preflight.assert_called_once()
            self.assertEqual(set(records), {"nested/source", "script"})
            self.assertEqual((destination / "nested/source").read_bytes(), b"source")
            self.assertEqual((destination / "script").stat().st_mode & 0o777, 0o755)
            with patch.object(materialization, "_preflight_harness"), self.assertRaises(FileExistsError):
                materialization.materialize(root, destination, revision, git_query=query)
            (destination / "script").chmod(0o644)
            with self.assertRaisesRegex(ValueError, "historical source file differs"):
                materialization.verify_materialized(root, destination, revision, git_query=query)
            (destination / "script").chmod(0o755)
            (destination / "nested/source").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "historical source file differs"):
                materialization.verify_materialized(root, destination, revision, git_query=query)
            (destination / "nested/source").write_bytes(b"source")
            (destination / "extra").mkdir()
            with self.assertRaisesRegex(ValueError, "historical source file inventory differs"):
                materialization.verify_materialized(root, destination, revision, git_query=query)
