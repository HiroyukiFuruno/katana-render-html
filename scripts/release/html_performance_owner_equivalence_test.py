"""Regressions for migration of the reviewed harness into its HTML owner."""
from __future__ import annotations

import hashlib
import subprocess
import unittest
from pathlib import Path

import html_performance_harness_equivalence as equivalence
import html_performance_owner_equivalence as owner


def harness_sources(revision: str) -> dict[str, bytes]:
    root = Path(__file__).resolve().parents[2]
    paths = subprocess.check_output(
        ["git", "--no-replace-objects", "ls-tree", "-r", "--name-only", revision,
         "--", equivalence.ROOT], cwd=root, text=True,
    ).splitlines()
    return {path: subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{revision}:{path}"], cwd=root,
    ) for path in paths}


class OwnerEquivalenceTest(unittest.TestCase):
    def test_owner_manifest_rejects_staging_path_until_registry_binding(self) -> None:
        root = Path(__file__).resolve().parents[2]
        old = subprocess.check_output(
            ["git", "--no-replace-objects", "show", "805d199265c015b515af11f3e5db640a59203d04:" + equivalence.MANIFEST],
            cwd=root,
        )
        current = (root / equivalence.MANIFEST).read_bytes()
        lock = (root / "Cargo.lock").read_bytes()
        owner._owner_manifest_equivalent(old, current, lock)
        for reason, before, after in (
            ("registry-bound", b'katana-render-support = { version', b'katana-render-support = { path'),
            ("measured source", b'path = "../../../"', b'version = "=0.4.26"'),
            ("settings differ", b'features = ["resource"]', b'features = ["mount"]'),
            ("settings differ", b'baseline = ["dep:baseline"]', b'baseline = []'),
            ("settings differ", b'version = "=0.4.23"', b'version = "0.4.23"'),
        ):
            self.assertIn(before, current)
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                owner._owner_manifest_equivalent(old, current.replace(before, after), lock)

    def test_owner_main_accepts_only_mechanical_connection_rewrite(self) -> None:
        root = Path(__file__).resolve().parents[2]
        old = subprocess.check_output(
            ["git", "--no-replace-objects", "show", "805d199265c015b515af11f3e5db640a59203d04:" + equivalence.MAIN],
            cwd=root,
        )
        current = (root / equivalence.MAIN).read_bytes()
        owner._owner_main_equivalent(old, current)

    def test_owner_transition_preserves_original_probe_bytes(self) -> None:
        root = Path(__file__).resolve().parents[2]
        old_head = "a6b21479204f13feb41eeb3e668c97b0781ab7e0"
        fixed_head = "805d199265c015b515af11f3e5db640a59203d04"
        old = harness_sources(old_head)
        fixed = harness_sources(fixed_head)
        current = harness_sources("HEAD")
        for path in owner._OWNER_MOVED_FILES.values():
            fixed[path] = subprocess.check_output(
                ["git", "--no-replace-objects", "show", fixed_head + ":" + path], cwd=root
            )
        current[equivalence.MANIFEST] = (root / equivalence.MANIFEST).read_bytes()
        current["Cargo.lock"] = (root / "Cargo.lock").read_bytes()
        snapshots = {old_head: old, fixed_head: fixed, "HEAD": current}

        def records(snapshot: dict[str, bytes]) -> equivalence.Records:
            return {path: (hashlib.sha256(data).hexdigest(), len(data)) for path, data in snapshot.items()}

        def read(revision: str, path: str) -> bytes:
            return snapshots[revision][path]

        owner.verify_owner_harness_sources(
            records(old), records(fixed), records(current), old_head, fixed_head, read
        )
        missing = records(current)
        del missing["Cargo.lock"]
        with self.assertRaisesRegex(ValueError, "owner product Cargo.lock"):
            owner.verify_owner_harness_sources(
                records(old), records(fixed), missing, old_head, fixed_head, read
            )
        current[equivalence.PROBE_FRAME] += b"\n"
        with self.assertRaisesRegex(ValueError, "owner moved harness source differs"):
            owner.verify_owner_harness_sources(
                records(old), records(fixed), records(current), old_head, fixed_head, read
            )
