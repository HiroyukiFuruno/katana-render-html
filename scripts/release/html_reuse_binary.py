from __future__ import annotations

import subprocess
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

import html_performance_source_reuse as reuse
from html_performance_source_reuse import validate_reuse_source
from html_reuse_history import (
    git,
)
from verify_html_performance_evidence import (
    committed_records,
)


class SameBinaryReuseTest(unittest.TestCase):
    def test_same_binary_source_scope_and_real_git_membership(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            paths = {
                "crates/katana-render-runtime/src/old.rs": b"old",
                "crates/katana-render-runtime/src/deleted.rs": b"deleted",
                "crates/katana-render-runtime/vendor/svg-engine/usvg/writer.rs": b"vendor",
                "crates/katana-render-runtime/vendor/svg-engine/PROVENANCE.json": b"metadata",
                "crates/katana-render-runtime/build.rs": b"build",
                "Cargo.lock": b"lock",
                "tests/fixtures/input.html": b"input",
            }
            for name, data in paths.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            git(root, "init", "-q")
            git(root, "add", ".")
            git(root, "-c", "user.name=Unit", "-c", "user.email=unit@example.invalid",
                "commit", "-qm", "old")
            old = git(root, "rev-parse", "HEAD").strip()
            (root / "crates/katana-render-runtime/src/old.rs").write_bytes(b"changed")
            (root / "crates/katana-render-runtime/src/deleted.rs").unlink()
            (root / "crates/katana-render-runtime/src/new.rs").write_bytes(b"new")
            git(root, "add", "-A")
            git(root, "-c", "user.name=Unit", "-c", "user.email=unit@example.invalid",
                "commit", "-qm", "new")
            current = git(root, "rev-parse", "HEAD").strip()
            measured = committed_records(root, old)
            live = committed_records(root, current)
            def text_query(args: Sequence[str]) -> str:
                return git(root, *args)
            def bytes_query(args: Sequence[str]) -> bytes:
                return subprocess.check_output(["git", "-C", str(root), *args])
            def check(*, same_binary: bool = True) -> reuse.SourceReuseContext:
                return validate_reuse_source(root, old, live, measured, text_query, bytes_query,
                                             same_binary_rust=same_binary)
            self.assertTrue(check().artifact_equivalence)
            with self.assertRaises(ValueError):
                check(same_binary=False)
            (root / "Cargo.lock").write_bytes(b"dirty")
            with self.assertRaises(ValueError):
                check()
            (root / "Cargo.lock").write_bytes(b"lock")
            vendor = root / "crates/katana-render-runtime/vendor/svg-engine/usvg/writer.rs"
            vendor.write_bytes(b"changed")
            git(root, "add", str(vendor))
            git(root, "-c", "user.name=Unit", "-c", "user.email=unit@example.invalid",
                "commit", "-qm", "unsynchronised vendor")
            live = committed_records(root, git(root, "rev-parse", "HEAD").strip())
            with self.assertRaisesRegex(ValueError, "provenance cohort differs"):
                check()
            vendor.write_bytes(b"vendor")
            git(root, "add", str(vendor))
            git(root, "-c", "user.name=Unit", "-c", "user.email=unit@example.invalid",
                "commit", "-qm", "restore vendor")
            live = committed_records(root, git(root, "rev-parse", "HEAD").strip())
            for name in ("Cargo.lock", "crates/katana-render-runtime/build.rs",
                         "tests/fixtures/input.html",
                         "crates/katana-render-runtime/vendor/svg-engine/PROVENANCE.json"):
                path = root / name
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                git(root, "add", name)
                git(root, "-c", "user.name=Unit", "-c", "user.email=unit@example.invalid",
                    "commit", "-qm", "unsafe")
                live = committed_records(root, git(root, "rev-parse", "HEAD").strip())
                with self.subTest(path=name), self.assertRaises(ValueError):
                    check()
                path.write_bytes(original)
                git(root, "add", name)
                git(root, "-c", "user.name=Unit", "-c", "user.email=unit@example.invalid",
                    "commit", "-qm", "restore")
                live = committed_records(root, git(root, "rev-parse", "HEAD").strip())
            (root / "crates/katana-render-runtime/src/new.rs").chmod(0o755)
            git(root, "update-index", "--chmod=+x", "crates/katana-render-runtime/src/new.rs")
            git(root, "-c", "user.name=Unit", "-c", "user.email=unit@example.invalid",
                "commit", "-qm", "unsafe mode")
            live = committed_records(root, git(root, "rev-parse", "HEAD").strip())
            with self.assertRaises(ValueError):
                check()

    def test_svg_provenance_cohort_is_exact_and_keeps_licenses_and_inventory(self) -> None:
        repository = Path(__file__).resolve().parents[2]
        base = reuse.SAME_BINARY_REVIEWED_BASE
        measured = committed_records(repository, base)
        tree = subprocess.check_output(["git", "-C", str(repository), "ls-tree", "-r", "-z", base])
        modes = reuse._modes(tree)
        current = dict(measured)
        prefix = "crates/katana-render-runtime/vendor/svg-engine/"
        current[prefix + "PROVENANCE.json"] = (
            "07c779270618a9c2d0133367f247abf09bf2227b83b8af8bca3e64bc1fa9e145", 28884)
        current[prefix + "usvg/writer.rs"] = (
            "c73e39790272815346f2640bf582e17e0768db002da2b54f0c74f8c6e19f88ec", 60490)
        current[prefix + "resvg/filter/component_transfer.rs"] = (
            "734564bd09c8a77fae2f04104bcaeee6117e329ccb8bfa3040ae91829500857b", 2373)
        program = "scripts/runtime-assets/svg-engine-provenance.ts"
        current[program] = ("f57f6244c0b4557592b0a2b2eaca20ca0906d27deff4c20796e6025b9def57a5", 5233)
        self.assertTrue(reuse.reviewed_svg_provenance_change(measured, current, modes, modes))
        for path in (prefix + "PROVENANCE.json", prefix + "usvg/writer.rs",
                     prefix + "resvg/filter/component_transfer.rs", prefix + "LICENSE-MIT",
                     prefix + "README.md", program):
            with self.subTest(path=path):
                changed = {**current, path: ("0" * 64, current[path][1])}
                self.assertFalse(reuse.reviewed_svg_provenance_change(measured, changed, modes, modes))
                self.assertFalse(reuse.reviewed_svg_provenance_change(
                    measured, current, modes, {**modes, path: "100755"}))
        added = {**current, prefix + "usvg/unknown.rs": ("0" * 64, 1)}
        self.assertFalse(reuse.reviewed_svg_provenance_change(measured, added, modes, modes))

    def test_v4_authenticates_fixed_historical_base_without_live_self_alias(self) -> None:
        repository = Path(__file__).resolve().parents[2]
        path = "scripts/release/html_performance_source_reuse.py"
        old = subprocess.check_output(["git", "-C", str(repository), "show",
                                       "a39bd810784a70c3bd34013256a437ad7239c9bd:" + path])
        base = subprocess.check_output(["git", "-C", str(repository), "show",
                                        reuse.SAME_BINARY_REVIEWED_BASE + ":" + path])
        self.assertTrue(reuse.v4_reassessment_program_change(
            path, old, base, old_mode="100644", new_mode="100644"))
        self.assertFalse(reuse.v4_reassessment_program_change(
            path, old, base + b" ", old_mode="100644", new_mode="100644"))
