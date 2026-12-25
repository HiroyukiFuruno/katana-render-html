from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_lifecycle import LifecycleFixture
from shared_native_process import process_proof


@unittest.skipUnless(os.name == "posix", "actual POSIX lifecycle only")
class ProcessFailureTest(LifecycleFixture):
    def test_symbolic_cat_file_batch_input_is_never_cached(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root, source_path = self.create_git_fixture(Path(temporary))
            query = typed_producer._make_git_query(self.logs, scratch_root=self.logs.parent.resolve())
            first = query(root, ("cat-file", "--batch"), b"HEAD\n", False)
            source_path.write_text("value = 2\n")
            self.commit_git_fixture(root, "updated fixture")
            second = query(root, ("cat-file", "--batch"), b"HEAD\n", False)
            self.assertNotEqual(first, second)
            lifecycle_records = list(self.logs.glob("tool-query-*/lifecycle.json"))
            symbolic_calls = [path for path in lifecycle_records
                              if gate._array(gate.read_json(path)["argv"], "Git argv")[-2:]
                              == ["cat-file", "--batch"]]
            self.assertEqual(len(symbolic_calls), 2)

    def test_lifecycle_record_write_failure_keeps_primary_command_failure(self) -> None:
        original_write = process_proof.write

        def fail_lifecycle_record(path: Path, value: object) -> process_proof.FilePin:
            if path.name == "lifecycle.json":
                raise OSError("lifecycle record unavailable")
            return original_write(path, value)

        with patch.object(process_proof, "write", side_effect=fail_lifecycle_record):
            with self.assertRaisesRegex(RuntimeError, "lifecycle record write failed") as caught:
                self.invoke("nonzero")
        self.assertIn("CalledProcessError", str(caught.exception))
        self.assertIn("lifecycle record unavailable", str(caught.exception))
        self.assertIsInstance(caught.exception.__cause__, subprocess.CalledProcessError)
