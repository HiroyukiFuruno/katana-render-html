from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_lifecycle import LifecycleFixture


@unittest.skipUnless(os.name == "posix", "actual POSIX lifecycle only")
class ProcessInputTest(LifecycleFixture):
    def test_binary_stdin_uses_regular_file_and_reaches_child(self) -> None:
        payload = b"complete object-id batch input\n"
        code = "import os,stat; assert stat.S_ISREG(os.fstat(0).st_mode); os.write(1, os.read(0, 4096))"
        completed = typed_producer._measurement_command(
            [sys.executable, "-c", code], role="tool-query", log_directory=self.logs,
            input_bytes=payload,
        )
        self.assertEqual(completed.stdout, payload)
        self.assertEqual(completed.returncode, 0)
        records = list(self.logs.glob("tool-query-*/lifecycle.json"))
        self.assertEqual(len(records), 1)
        self.assertTrue(gate.read_json(records[0])["groupClosed"])

    def test_immutable_git_batches_do_not_retain_raw_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root, source_path = self.create_git_fixture(Path(temporary))
            first_oid = gate.git(root, "rev-parse", "HEAD:source.py").strip()
            source_path.write_text("second source\n")
            self.commit_git_fixture(root, "second source")
            second_oid = gate.git(root, "rev-parse", "HEAD:source.py").strip()
            self.assertNotEqual(first_oid, second_oid)
            query = typed_producer._make_git_query(self.logs, scratch_root=self.logs.parent.resolve())
            argv = ("cat-file", "--batch")
            first_input, second_input = (oid.encode("ascii") + b"\n" for oid in (first_oid, second_oid))
            first = query(root, argv, first_input, False)
            second = query(root, argv, second_input, False)
            self.assertEqual(query(root, argv, first_input, False), first)
            for payload, object_id, content in ((first, first_oid, b"value = 1\n"),
                                                (second, second_oid, b"second source\n")):
                self.assertEqual(payload, f"{object_id} blob {len(content)}\n".encode() + content + b"\n")
            scratch = self.logs.parent / "html-performance-transport-scratch"
            self.assertFalse(self.logs.exists())
            self.assertEqual(list(scratch.iterdir()), [])
            with self.assertRaises(subprocess.CalledProcessError):
                query(Path(temporary), argv, first_input, False)
            self.assertEqual(list(scratch.iterdir()), [])

    def test_producer_git_query_reads_real_temporary_repository(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root, source_path = self.create_git_fixture(Path(temporary))
            git_query = typed_producer._make_git_query(self.logs, scratch_root=self.logs.parent.resolve())
            snapshot = typed_producer.source(root, git_query=git_query)
            self.assertEqual(typed_producer.source(root, git_query=git_query), snapshot)
            self.assertEqual(snapshot["head"], gate.git(root, "rev-parse", "HEAD").strip())
            records = gate.records_map(snapshot["files"])
            self.assertIn(str(source_path), records)
            self.assertEqual(records[str(source_path)], (gate.sha256(source_path), source_path.stat().st_size))
            lifecycle_records = list(self.logs.glob("tool-query-*/lifecycle.json"))
            cat_file_calls = [path for path in lifecycle_records
                              if gate._array(gate.read_json(path)["argv"], "Git argv")[-2:]
                              == ["cat-file", "--batch"]]
            self.assertEqual(cat_file_calls, [])
            for path in lifecycle_records:
                row = gate.read_json(path)
                self.assertTrue(row["groupClosed"])
                self.assertTrue(row["rawFdsClosed"])
            source_path.write_text("value = 2\n")
            self.commit_git_fixture(root, "updated fixture")
            updated = typed_producer.source(root, git_query=git_query)
            self.assertNotEqual(updated["head"], snapshot["head"])
            updated_lifecycles = list(self.logs.glob("tool-query-*/lifecycle.json"))
            updated_cat_file_calls = [path for path in updated_lifecycles
                                      if gate._array(gate.read_json(path)["argv"], "Git argv")[-2:]
                                      == ["cat-file", "--batch"]]
            self.assertEqual(updated_cat_file_calls, [])
