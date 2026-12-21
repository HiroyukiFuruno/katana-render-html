from __future__ import annotations

import os
import subprocess
import unittest

from html_measurement_fixture_lifecycle import LifecycleFixture


@unittest.skipUnless(os.name == "posix", "actual POSIX lifecycle only")
class NativeExitTest(LifecycleFixture):
    def test_actual_exit_keeps_raw_channels_and_group_closure(self) -> None:
        completed = self.invoke("exit")
        self.assertEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, b"fixture stdout\n")
        self.assertEqual(completed.stderr, b"fixture stderr\n")
        self.assertEqual(self.evidence()["exitCode"], 0)

    def test_actual_nonzero_preserves_original_error_and_raw(self) -> None:
        with self.assertRaises(subprocess.CalledProcessError) as caught:
            self.invoke("nonzero")
        self.assertEqual(caught.exception.returncode, 7)
        self.assertEqual(caught.exception.stdout, b"fixture stdout\n")
        self.assertEqual(caught.exception.stderr, b"fixture stderr\n")
        self.assertEqual(self.evidence()["exitCode"], 7)

    def test_actual_successful_parent_cannot_leave_stream_holding_child(self) -> None:
        completed = self.invoke("parent")
        self.assertEqual(completed.returncode, 0)
        self.assertIn(b"child=", completed.stdout)
        self.evidence()
