from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import html_performance_owner_lock as owner_lock


class OwnerHarnessLockTest(unittest.TestCase):
    def _temporary_root(self) -> Path:
        return Path(self.enterContext(tempfile.TemporaryDirectory(prefix="html-owner-lock-"))).resolve()

    def _root(self, current: bytes) -> Path:
        root = self._temporary_root()
        lock = root / "scripts/html/performance-harness/Cargo.lock"
        lock.parent.mkdir(parents=True)
        (root / "Cargo.lock").write_bytes(b"product")
        lock.write_bytes(current)
        return root

    def test_head_and_split_closure_accept_current_lock(self) -> None:
        current = b"current-lock"
        parent = b"pinned-parent"
        root = self._root(current)
        with (
            patch.object(owner_lock, "_head_lock_bytes", side_effect=[current, b"product"]),
            patch.object(owner_lock, "load_pinned_parent_lock", return_value=parent),
            patch.object(owner_lock, "verify_split_harness_closure") as verify,
        ):
            value, digest = owner_lock.admit_owner_harness_lock(root)
        self.assertEqual(value, current)
        self.assertEqual(digest, hashlib.sha256(current).hexdigest())
        verify.assert_called_once_with(parent, current, owner_lock.PARENT_LOCK_SHA256, product_lock=b"product")

    def test_head_lock_difference_is_rejected(self) -> None:
        root = self._root(b"working-lock")
        with patch.object(owner_lock, "_head_lock_bytes", return_value=b"old-lock"):
            with self.assertRaisesRegex(ValueError, "differs from HEAD"):
                owner_lock.admit_owner_harness_lock(root)

    def test_split_closure_change_is_rejected(self) -> None:
        current = b"current-lock"
        root = self._root(current)
        with (
            patch.object(owner_lock, "_head_lock_bytes", side_effect=[current, b"product"]),
            patch.object(owner_lock, "load_pinned_parent_lock", return_value=b"parent"),
            patch.object(
                owner_lock,
                "verify_split_harness_closure",
                side_effect=ValueError("HTML split harness non-SDK Cargo dependency closure differs"),
            ),
        ):
            with self.assertRaisesRegex(ValueError, "closure differs"):
                owner_lock.admit_owner_harness_lock(root)

    def test_product_lock_must_match_head_independently(self) -> None:
        root = self._root(b"harness")
        with patch.object(owner_lock, "_head_lock_bytes", side_effect=[b"harness", b"other"]):
            with self.assertRaisesRegex(ValueError, "product Cargo.lock differs from HEAD"):
                owner_lock.admit_owner_harness_lock(root)

    def test_symlink_lock_is_rejected(self) -> None:
        root = self._temporary_root()
        lock = root / "scripts/html/performance-harness/Cargo.lock"
        lock.parent.mkdir(parents=True)
        target = root / "outside.lock"
        target.write_bytes(b"lock")
        lock.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "regular file"):
            owner_lock.admit_owner_harness_lock(root)

    def test_symlink_ancestor_is_rejected(self) -> None:
        temp = self._temporary_root()
        real_root = temp / "real"
        lock = real_root / "scripts/html/performance-harness/Cargo.lock"
        lock.parent.mkdir(parents=True)
        lock.write_bytes(b"lock")
        alias_parent = temp / "alias"
        alias_parent.symlink_to(real_root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "canonical directory"):
            owner_lock.admit_owner_harness_lock(alias_parent)

    def test_symlink_directory_inside_repository_is_rejected(self) -> None:
        root = self._temporary_root()
        actual = root / "actual-scripts"
        lock = actual / "html/performance-harness/Cargo.lock"
        lock.parent.mkdir(parents=True)
        lock.write_bytes(b"lock")
        (root / "scripts").symlink_to(actual, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "regular file"):
            owner_lock.admit_owner_harness_lock(root)


if __name__ == "__main__":
    unittest.main()
