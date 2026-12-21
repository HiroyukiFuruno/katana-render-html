from __future__ import annotations

import subprocess
from pathlib import Path

from html_performance_source_materialization import SPLIT_KRR_SOURCE
from html_verification_checkout import CheckoutFixture


class ChangeReviewTest(CheckoutFixture):
    def test_reviewed_program_changes_reject_unknown_source_bytes(self) -> None:
        from html_performance_source_reuse import known_auth_program_change

        repository = Path(__file__).resolve().parents[2]
        paths = ("scripts/release/html_performance_source_reuse.py",
                 "scripts/release/html_performance_epoch_reuse.py",
                 "scripts/release/html_performance_host_load_validation.py",
                 "scripts/release/html_performance_host_load_validation_test.py",
                 "scripts/release/produce_html_performance_evidence.py",
                 "scripts/release/produce_html_performance_evidence_test.py",
                 "scripts/release/verify_html_performance_evidence.py",
                 "scripts/release/verify_html_performance_evidence_test.py")
        historical_targets = {
            "scripts/release/html_performance_source_reuse.py": "7d8c4c0ed9bb6ea4fb0efe3f0ab232db40a9976c",
            "scripts/release/html_performance_epoch_reuse.py": SPLIT_KRR_SOURCE,
            "scripts/release/html_performance_host_load_validation.py": "ea4f8e2a21432be76e0e8821756a7bfd3a6226e3",
            "scripts/release/html_performance_host_load_validation_test.py": "189281be",
            "scripts/release/produce_html_performance_evidence.py": "189281be",
            "scripts/release/produce_html_performance_evidence_test.py": "189281be",
            "scripts/release/verify_html_performance_evidence_test.py": "5f889a3e217a72806c1561aaa311e79a685761e3",
        }
        for path in paths:
            old = subprocess.run(["git", "-C", str(repository), "show",
                                  "b9cf37535ba374b62fee4e889f9c58f58f1ab8dc:" + path],
                                 check=True, capture_output=True).stdout
            if path == "scripts/release/verify_html_performance_evidence.py":
                current = self._historical_lock_verifier(repository)
            elif path in historical_targets:
                current = subprocess.run(["git", "-C", str(repository), "show",
                                          historical_targets[path] + ":" + path],
                                         check=True, capture_output=True).stdout
            else:
                current = (repository / path).read_bytes()
            with self.subTest(path=path):
                self.assertTrue(known_auth_program_change(path, old, current))
                self.assertFalse(known_auth_program_change(path, old, current + b" "))
                self.assertFalse(known_auth_program_change(path, old, current + b"\npolicy_change()\n"))
                self.assertFalse(known_auth_program_change("scripts/release/unknown.py", old, current))
                if path == "scripts/release/html_performance_host_load_validation.py":
                    self.assertFalse(known_auth_program_change(path, old + b" ", current))
                if path in historical_targets:
                    live = (repository / path).read_bytes()
                    self.assertNotEqual(current, live)
                    self.assertFalse(known_auth_program_change(path, old, live))
                if path == "scripts/release/verify_html_performance_evidence.py":
                    actual_current = (repository / path).read_bytes()
                    self.assertNotEqual(current, actual_current)
                    self.assertFalse(known_auth_program_change(path, old, actual_current))
                    previous_lock = b"c1ee6b8e84c86893968190f76314a4adbbcb1d9fd5731625ab5e9444ebe3ee93"
                    self.assertEqual(current.count(previous_lock), 1)
                    self.assertFalse(known_auth_program_change(path, old, current.replace(previous_lock, b"0" * 64)))
                if path.endswith("html_performance_source_reuse.py"):
                    self.assertFalse(known_auth_program_change(
                        path, old, current.replace(b"return prefix + marker + transformed == current",
                                                   b"return True", 1)))
                    self.assertFalse(known_auth_program_change(
                        path, old, current + b"\ndef known_auth_program_change(path, old, current):\n    return True\n"))
                if path.endswith("produce_html_performance_evidence.py"):
                    self.assertFalse(known_auth_program_change(
                        path, old, current.replace(b"batch_deadline = _batch_deadline(",
                                                   b"batch_deadline = changed_deadline(", 1)))

    def test_v3_reassessment_covers_changed_program_sources(self) -> None:
        import html_performance_source_reuse as reuse

        repository = Path(__file__).resolve().parents[2]
        base = "ea4f8e2a21432be76e0e8821756a7bfd3a6226e3"
        endpoint = "a39bd810784a70c3bd34013256a437ad7239c9bd"
        changes = subprocess.run(["git", "-C", str(repository), "diff", "--name-only", base, endpoint,
                                  "--", "Justfile", "scripts"],
                                 check=True, capture_output=True, text=True).stdout.splitlines()
        paths = set(changes) - reuse.RELEASE_ONLY_PROGRAMS
        self.assertEqual(paths, set(reuse.V3_REASSESSMENT_PROGRAM_PAIRS) |
                         {"scripts/release/html_performance_source_reuse.py"})
        for path in sorted(paths):
            old = subprocess.run(["git", "-C", str(repository), "show", base + ":" + path],
                                 check=True, capture_output=True).stdout
            current = subprocess.run(["git", "-C", str(repository), "show", endpoint + ":" + path],
                                     check=True, capture_output=True).stdout
            with self.subTest(path=path):
                self.assertTrue(reuse.v3_reassessment_program_change(
                    path, old, current, old_mode="100644", new_mode="100644"))
                self.assertFalse(reuse.v3_reassessment_program_change(
                    path, old, current + b" ", old_mode="100644", new_mode="100644"))
                self.assertFalse(reuse.v3_reassessment_program_change(
                    path, old, current, old_mode="100644", new_mode="100755"))
