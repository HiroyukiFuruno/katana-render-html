from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import html_performance_owner_lock
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate


class OwnerLockTest(unittest.TestCase):
    def test_legacy_harness_uses_its_original_fixed_lock(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            with patch.object(gate, "sha256", return_value=gate.LOCK_SHA), \
                 patch.object(html_performance_owner_lock,
                              "admit_owner_harness_lock") as admit:
                self.assertIsNone(typed_producer._fresh_owner_harness_lock(root))
            admit.assert_not_called()

    def test_split_harness_rechecks_current_lock(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            owner_lock = (b"current harness lock", "b" * 64)
            with patch.object(gate, "sha256", return_value=owner_lock[1]), \
                 patch.object(html_performance_owner_lock,
                              "admit_owner_harness_lock", return_value=owner_lock) as admit:
                self.assertEqual(
                    typed_producer._fresh_owner_harness_lock(root),
                    owner_lock,
                )
            admit.assert_called_once_with(root)

    def test_rejects_owner_lock_digest_different_from_current_harness(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            with patch.object(gate, "sha256", return_value="b" * 64), \
                 patch.object(html_performance_owner_lock,
                              "admit_owner_harness_lock", return_value=(b"changed", "a" * 64)):
                with self.assertRaisesRegex(ValueError, "owner harness lock differs"):
                    typed_producer._fresh_owner_harness_lock(root)
