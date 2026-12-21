from __future__ import annotations

import hashlib
import subprocess
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import patch

import html_performance_source_reuse as reuse
from html_reuse_history import (
    git,
    historical_reuse_endpoint,
)
from verify_html_performance_evidence import (
    _v3_authenticate_programs,
    committed_records,
)


class LauncherReuseTest(unittest.TestCase):
    def test_test_only_cohort_requires_exact_records_modes_and_anchors(self) -> None:
        root = Path(__file__).resolve().parents[2]
        head = "d5ca9a64"
        target = "faf85d7c12770fb41154ce548347de5c408025d7"
        names = git(root, "diff", "--name-only", head, target, "--", "crates").splitlines()
        self.assertEqual(len(names), 20)
        measured = committed_records(root, head)
        tree = subprocess.check_output(["git", "-C", str(root), "ls-tree", "-r", "-z", head])
        old_modes = reuse._modes(tree)
        target_tree = subprocess.check_output(["git", "-C", str(root), "ls-tree", "-r", "-z", target])
        target_modes = reuse._modes(target_tree)
        current, new_modes = dict(measured), dict(old_modes)
        for name in names:
            data = subprocess.check_output(["git", "-C", str(root), "show", target + ":" + name])
            current[name] = (hashlib.sha256(data).hexdigest(), len(data))
            new_modes[name] = target_modes[name]
        cached: dict[str, bytes] = {}
        def git_bytes(args: Sequence[str]) -> bytes:
            if args[1] not in cached:
                cached[args[1]] = subprocess.check_output(["git", "-C", str(root), *args])
            return cached[args[1]]
        def check(records: reuse.Records, modes: dict[str, str], *, allow: bool = True) -> tuple[set[str], set[str]]:
            return reuse._specific_source_changes(root, head, records, measured, old_modes, modes,
                                                  git_bytes, allow_test_changes=allow)
        target_cache: dict[str, bytes] = {}
        def target_bytes(path: Path) -> bytes:
            name = str(path.relative_to(root))
            if name not in target_cache:
                target_cache[name] = subprocess.check_output(["git", "-C", str(root), "show", target + ":" + name])
            return target_cache[name]
        with patch.object(Path, "read_bytes", autospec=True, side_effect=target_bytes):
            approved, added = check(current, new_modes)
            self.assertEqual(approved, set(names))
            self.assertEqual(added, set(names) - measured.keys())
            self.assertEqual(len(added), 7)
            with self.assertRaises(ValueError):
                check(current, new_modes, allow=False)
            for name in names:
                with self.subTest(path=name):
                    with self.assertRaises(ValueError):
                        check({**current, name: ("0" * 64, current[name][1])}, new_modes)
                    with self.assertRaises(ValueError):
                        check(current, {**new_modes, name: "100755"})
                    missing = dict(current)
                    missing.pop(name)
                    with self.assertRaises(ValueError):
                        check(missing, new_modes)
            anchor = "crates/kdr-linter/src/bin/mathjax_consumer_facts.rs"
            with self.assertRaises(ValueError):
                check({**current, anchor: ("0" * 64, current[anchor][1])}, new_modes)
            with self.assertRaises(ValueError):
                check(current, {**new_modes, anchor: "100755"})

    def test_just_launcher_cohort_actual_git_endpoints(self) -> None:
        root = Path(__file__).resolve().parents[2]
        target = "a2fab616"
        paths = git(root, "diff", "--name-only", "d5ca9a64", target, "--", "Justfile", "scripts").splitlines()
        self.assertEqual(len(paths), 19)
        for head in ("d5ca9a64", "5cac0ae4"):
            old_items = tuple((path, checksum, size) for path, (checksum, size)
                              in sorted(committed_records(root, head).items())
                              if path.startswith("scripts/") or path == "Justfile")
            new_items = tuple((path, checksum, size) for path, (checksum, size)
                              in sorted(committed_records(root, target).items())
                              if path.startswith("scripts/") or path == "Justfile")
            self.assertEqual(_v3_authenticate_programs(root, head, old_items, ((target, new_items),),
                             git_query=None), old_items)
            for path in paths:
                old = subprocess.check_output(["git", "-C", str(root), "show", head + ":" + path])
                new = subprocess.check_output(["git", "-C", str(root), "show", target + ":" + path])
                before = (hashlib.sha256(old).hexdigest(), len(old))
                after = (hashlib.sha256(new).hexdigest(), len(new))
                old_mode = git(root, "ls-tree", head, "--", path).split()[0]
                new_mode = git(root, "ls-tree", target, "--", path).split()[0]
                with self.subTest(head=head, path=path):
                    self.assertTrue(reuse.validation_cohort_change(path, before, after, old_mode, new_mode))
                    self.assertFalse(reuse.validation_cohort_change(path, before,
                                     (hashlib.sha256(new + b" ").hexdigest(), len(new) + 1), old_mode, new_mode))
                    self.assertFalse(reuse.validation_cohort_change(path, before, after, old_mode, "100755"))
                    self.assertFalse(reuse.validation_cohort_change(path, before, None, old_mode, None))
        for name in ("html_performance_source_reuse.py", "html_performance_source_reuse_test.py"):
            path = "scripts/release/" + name
            old = subprocess.check_output(["git", "-C", str(root), "show", "d5ca9a64:" + path])
            new = historical_reuse_endpoint(root, path)
            before = (hashlib.sha256(old).hexdigest(), len(old))
            after = (hashlib.sha256(new).hexdigest(), len(new))
            self.assertTrue(reuse.validation_cohort_change(path, before, after, "100644", "100644"))
            self.assertFalse(reuse.validation_cohort_change(path, before, after, "100644", "100755"))
            self.assertFalse(reuse.validation_cohort_change(path, before,
                             (hashlib.sha256(new + b" ").hexdigest(), len(new) + 1), "100644", "100644"))
            if name == "html_performance_source_reuse_test.py":
                live = (root / path).read_bytes()
                self.assertFalse(reuse.validation_cohort_change(
                    path, before, (hashlib.sha256(live).hexdigest(), len(live)), "100644", "100644"))
            if name == "html_performance_source_reuse.py":
                self.assertTrue(reuse.known_auth_program_change(path, old, new))
                self.assertFalse(reuse.known_auth_program_change(path, old + b" ", new))
