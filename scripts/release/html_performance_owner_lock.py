"""Admit the split HTML performance harness Cargo.lock identity."""
from __future__ import annotations

import argparse
import hashlib
import os
import stat
import subprocess
from pathlib import Path

from html_performance_harness_dependency_closure import (
    load_pinned_parent_lock,
    verify_split_harness_closure,
)
from html_performance_reference import PARENT_LOCK_SHA256

_HARNESS_LOCK = Path("scripts/html/performance-harness/Cargo.lock")


def _physical_lock_bytes(path: Path) -> bytes:
    try:
        before = os.lstat(path)
    except OSError as error:
        raise ValueError("HTML performance harness Cargo.lock is unavailable") from error
    if not stat.S_ISREG(before.st_mode) or path.resolve(strict=True) != path:
        raise ValueError("HTML performance harness Cargo.lock must be a regular file")
    try:
        value = path.read_bytes()
        after = os.lstat(path)
    except OSError as error:
        raise ValueError("HTML performance harness Cargo.lock cannot be read") from error
    if (
        (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
        != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
    ):
        raise ValueError("HTML performance harness Cargo.lock changed while being read")
    return value


def _head_lock_bytes(root: Path, relative: Path = _HARNESS_LOCK) -> bytes:
    completed = subprocess.run(
        ["git", "--no-replace-objects", "show", f"HEAD:{relative.as_posix()}"],
        cwd=root,
        check=False,
        capture_output=True,
    )
    if completed.returncode != 0 or not isinstance(completed.stdout, bytes):
        raise ValueError("HTML performance harness HEAD Cargo.lock is unavailable")
    return completed.stdout


def committed_product_lock(root: Path) -> bytes:
    product = _physical_lock_bytes(root / "Cargo.lock")
    if product != _head_lock_bytes(root, Path("Cargo.lock")):
        raise ValueError("HTML product Cargo.lock differs from HEAD")
    return product


def admit_owner_harness_lock(root: Path) -> tuple[bytes, str]:
    """Return the current lock only after HEAD and split-closure admission."""
    if not root.is_absolute() or root.resolve(strict=True) != root:
        raise ValueError("HTML performance repository root must be a canonical directory")
    current = _physical_lock_bytes(root / _HARNESS_LOCK)
    if current != _head_lock_bytes(root):
        raise ValueError("HTML performance harness Cargo.lock differs from HEAD")
    product = committed_product_lock(root)
    parent = load_pinned_parent_lock(root)
    verify_split_harness_closure(parent, current, PARENT_LOCK_SHA256, product_lock=product)
    return current, hashlib.sha256(current).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    args = parser.parse_args()
    try:
        lock, digest = admit_owner_harness_lock(args.repo)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"sha256={digest} size={len(lock)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
