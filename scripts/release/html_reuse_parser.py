from __future__ import annotations

import hashlib
import subprocess
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

import html_performance_source_reuse as reuse
from html_performance_source_reuse import validate_reuse_source


class ParserReuseTest(unittest.TestCase):
    def test_release_manifest_pin_normalization_requires_unique_exact_declarations(self) -> None:
        manifest = b'REQUIRED_RELEASE_MANIFEST_SHA256 = "' + b"a" * 64 + b'"\n'
        snapshot = b'RELEASE_VALIDATION_SNAPSHOT = "' + b"b" * 40 + b'"\n'
        old = manifest + snapshot + b"verify_release()\n"
        updated = old.replace(b"a" * 64, b"c" * 64).replace(b"b" * 40, b"d" * 40)
        self.assertEqual(reuse._release_manifest_pin_source(old), reuse._release_manifest_pin_source(updated))
        self.assertNotEqual(reuse._release_manifest_pin_source(old),
                            reuse._release_manifest_pin_source(updated.replace(b"verify_release", b"skip_release")))
        self.assertIsNone(reuse._release_manifest_pin_source(updated + manifest))
        self.assertIsNone(reuse._release_manifest_pin_source(updated.replace(b"d" * 40, b"d" * 39)))

    def test_parse5_cohort_requires_exact_pair_and_same_binary_scope(self) -> None:
        repository = Path(__file__).resolve().parents[2]
        measured_head = reuse.SAME_BINARY_REVIEWED_BASE
        parse5_update = "6d2e83a2458f6fd297972ecb82ee22d359a4eab1"
        eligible_head = "a" * 40
        names = ("package.json", "bun.lock", "Cargo.lock")
        old_bytes = {name: (b"cargo" if name == "Cargo.lock" else
                     subprocess.check_output(["git", "-C", str(repository), "show",
                                              measured_head + ":" + name])) for name in names}
        new_bytes = {name: (b"cargo" if name == "Cargo.lock" else
                     subprocess.check_output(["git", "-C", str(repository), "show",
                                              parse5_update + ":" + name])) for name in names}
        def record(value: bytes) -> tuple[str, int]:
            return hashlib.sha256(value).hexdigest(), len(value)
        measured = {name: record(value) for name, value in old_bytes.items()}
        current = {name: record(value) for name, value in new_bytes.items()}
        old_modes = {name: "100644" for name in names}
        new_modes = dict(old_modes)
        def text_query(args: Sequence[str]) -> str:
            if args[0] == "rev-parse":
                return eligible_head
            if args[0] == "merge-base":
                return measured_head
            if args[0] == "status":
                return ""
            raise AssertionError(args)
        def bytes_query(args: Sequence[str]) -> bytes:
            if args[0] == "show":
                return old_bytes[args[1].split(":", 1)[1]]
            if args[0] == "ls-tree":
                modes = old_modes if args[-1] == measured_head else new_modes
                return b"".join(f"{mode} blob {'0' * 40}\t{name}\0".encode()
                                for name, mode in sorted(modes.items()))
            raise AssertionError(args)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for name, data in new_bytes.items():
                (root / name).write_bytes(data)
            def check(*, enabled: bool = True) -> reuse.SourceReuseContext:
                return validate_reuse_source(root, measured_head, current, measured, text_query, bytes_query,
                                             same_binary_rust=enabled)
            self.assertEqual(set(check().changed_paths), {"package.json", "bun.lock"})
            with self.assertRaises(ValueError):
                check(enabled=False)
            self.assertFalse(reuse._reviewed_parse5_cohort(
                root, "b" * 40, current, measured, old_modes, new_modes, bytes_query))
            for name in ("package.json", "bun.lock"):
                original = new_bytes[name]
                invalid = [old_bytes[name], original + b" "]
                if name == "bun.lock":
                    invalid.extend((original.replace(b'"entities": "^9.0.0"', b'"entities": "^8.0.0"'),
                                    original.replace(b"sha512-EcR/6W", b"sha512-FcR/6W")))
                for changed in invalid:
                    with self.subTest(path=name, changed=changed == old_bytes[name]):
                        (root / name).write_bytes(changed)
                        current[name] = record(changed)
                        with self.assertRaises(ValueError):
                            check()
                (root / name).write_bytes(original)
                current[name] = record(original)
                new_modes[name] = "100755"
                with self.assertRaises(ValueError):
                    check()
                new_modes[name] = "100644"
            current["Cargo.lock"] = record(b"changed")
            with self.assertRaises(ValueError):
                check()
            current["Cargo.lock"] = measured["Cargo.lock"]
            new_modes["extra/Cargo.lock"] = "100644"
            current["extra/Cargo.lock"] = record(b"new")
            with self.assertRaises(ValueError):
                check()
