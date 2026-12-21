from __future__ import annotations

import hashlib
import subprocess
import unittest
from pathlib import Path

import html_performance_source_reuse as reuse
from html_performance_source_materialization import SPLIT_KRR_SOURCE
from html_reuse_history import (
    git,
    historical_reuse_endpoint,
)
from verify_html_performance_evidence import (
    LOCK_SHA,
)


class EnvironmentReuseTest(unittest.TestCase):
    def test_promotion_environment_transition_is_exact(self) -> None:
        root = Path(__file__).resolve().parents[2]
        for name in ("html_performance_promotion.py", "html_performance_promotion_test.py"):
            path = "scripts/release/" + name
            new = subprocess.check_output(["git", "-C", str(root), "show",
                                           "5f889a3e217a72806c1561aaa311e79a685761e3:" + path])
            current = (hashlib.sha256(new).hexdigest(), len(new))
            live = (root / path).read_bytes()
            live_record = (hashlib.sha256(live).hexdigest(), len(live))
            for head in ("a476765c", "e1bc9abd"):
                old = subprocess.check_output(["git", "-C", str(root), "show", head + ":" + path])
                previous = (hashlib.sha256(old).hexdigest(), len(old))
                mode = git(root, "ls-tree", head, "--", path).split()[0]
                unknown = (hashlib.sha256(new + b" ").hexdigest(), len(new) + 1)
                with self.subTest(path=path, head=head):
                    self.assertTrue(reuse.validation_cohort_change(path, previous, current, mode, "100644"))
                    self.assertFalse(reuse.validation_cohort_change(path, previous, unknown, mode, "100644"))
                    self.assertFalse(reuse.validation_cohort_change(path, previous, current, mode, "100755"))
                    self.assertFalse(reuse.validation_cohort_change(path, previous, live_record, mode, "100644"))
        for name in ("html_performance_source_reuse.py", "html_performance_source_reuse_test.py"):
            path = "scripts/release/" + name
            old = subprocess.check_output(["git", "-C", str(root), "show", "e1bc9abd:" + path])
            new = historical_reuse_endpoint(root, path)
            previous = (hashlib.sha256(old).hexdigest(), len(old))
            current = (hashlib.sha256(new).hexdigest(), len(new))
            self.assertTrue(reuse.validation_cohort_change(path, previous, current, "100644", "100644"))
            self.assertFalse(reuse.validation_cohort_change(path, previous, current, "100644", "100755"))
            if name == "html_performance_source_reuse_test.py":
                live = (root / path).read_bytes()
                self.assertFalse(reuse.validation_cohort_change(
                    path, previous, (hashlib.sha256(live).hexdigest(), len(live)), "100644", "100644"))

    def test_format_cohort_from_current_sdk_source_is_exact(self) -> None:
        root = Path(__file__).resolve().parents[2]
        head = "a476765c"
        lock = "scripts/html/performance-harness/Cargo.lock"
        old_lock = subprocess.check_output(["git", "-C", str(root), "show", head + ":" + lock])
        self.assertEqual(hashlib.sha256(old_lock).hexdigest(),
                         "dc865c759e8b6493cc01bf7311309fb4dfb60e41db792abf5a288bb51d20dd9d")
        fixed_krr_lock = subprocess.check_output(["git", "--no-replace-objects", "-C", str(root),
                                                  "show", f"{SPLIT_KRR_SOURCE}:{lock}"])
        self.assertEqual(hashlib.sha256(fixed_krr_lock).hexdigest(), LOCK_SHA)
        names = ("html_performance_source_reuse.py", "html_performance_source_reuse_test.py",
                 "html_performance_epoch_reuse.py", "html_performance_epoch_reuse_test.py")
        for name in names:
            path = "scripts/release/" + name
            old = subprocess.check_output(["git", "-C", str(root), "show", head + ":" + path])
            new = historical_reuse_endpoint(root, path)
            before = (hashlib.sha256(old).hexdigest(), len(old))
            after = (hashlib.sha256(new).hexdigest(), len(new))
            with self.subTest(path=path):
                self.assertTrue(reuse.validation_cohort_change(path, before, after, "100644", "100644"))
                self.assertFalse(reuse.validation_cohort_change(path, before, after, "100644", "100755"))
                if name in {"html_performance_source_reuse_test.py", "html_performance_epoch_reuse.py",
                            "html_performance_epoch_reuse_test.py"}:
                    live = (root / path).read_bytes()
                    self.assertFalse(reuse.validation_cohort_change(
                        path, before, (hashlib.sha256(live).hexdigest(), len(live)), "100644", "100644"))

    def test_reviewed_drawio_format_transition_is_exact(self) -> None:
        root = Path(__file__).resolve().parents[2]
        path = "scripts/drawio/candidate-svg-rasterize.ts"
        old = subprocess.check_output(["git", "-C", str(root), "show", "637cd465:" + path])
        new = historical_reuse_endpoint(root, path)
        previous = (hashlib.sha256(old).hexdigest(), len(old))
        current = (hashlib.sha256(new).hexdigest(), len(new))
        unknown = (hashlib.sha256(new + b" ").hexdigest(), len(new) + 1)
        self.assertTrue(reuse.validation_cohort_change(path, None, previous, None, "100644"))
        self.assertTrue(reuse.validation_cohort_change(path, None, current, None, "100644"))
        self.assertTrue(reuse.validation_cohort_change(path, previous, current, "100644", "100644"))
        self.assertFalse(reuse.validation_cohort_change(path, previous, unknown, "100644", "100644"))
        self.assertFalse(reuse.validation_cohort_change(path, previous, current, "100644", "100755"))
        self.assertFalse(reuse.validation_cohort_change(path, previous, None, "100644", None))
        live = subprocess.check_output(["git", "--no-replace-objects", "-C", str(root),
                                        "show", f"{SPLIT_KRR_SOURCE}:{path}"])
        self.assertFalse(reuse.validation_cohort_change(
            path, previous, (hashlib.sha256(live).hexdigest(), len(live)), "100644", "100644"))
