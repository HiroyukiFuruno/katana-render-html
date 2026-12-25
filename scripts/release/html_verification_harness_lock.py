from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import html_performance_host_load_validation as host_load_validation
import html_performance_owner_lock
from html_verification_baseline_fixture import BaselineFixture
from html_verification_context import gate


class PerformanceEvidenceTest(BaselineFixture):
    def test_current_harness_lock_matches_explicit_pin(self) -> None:
        root = Path(__file__).resolve().parents[2]
        current_lock = root / gate.HARNESS_ROOT / "Cargo.lock"
        owner_lock, owner_sha = html_performance_owner_lock.admit_owner_harness_lock(root)
        self.assertEqual(current_lock.read_bytes(), owner_lock)
        self.assertEqual(gate.sha256(current_lock), owner_sha)
        host_load_validation.require_html_owner_cpu_observer_sources(root)

    def test_formal_verification_rejects_real_git_replace_refs(self) -> None:
        gate._verify_legacy_diagnostic(self.bundle, self.root)
        original = gate.git(self.root, "rev-parse", "HEAD").strip()
        source = self.root / "source.rs"
        source.write_text("fn main() { println!(\"replacement\"); }\n")
        subprocess.run(["git", "-C", str(self.root), "add", str(source)], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Unit", "-c",
                        "user.email=unit@example.invalid", "commit", "-qm", "replacement"], check=True)
        replacement = gate.git(self.root, "rev-parse", "HEAD").strip()
        subprocess.run(["git", "-C", str(self.root), "replace", original, replacement], check=True)
        with self.assertRaisesRegex(ValueError, "Git replacement refs"):
            gate._verify_legacy_diagnostic(self.bundle, self.root)

    def test_tampered_harness_lock_is_rejected(self) -> None:
        lock_path = self.root / gate.HARNESS_ROOT / "Cargo.lock"
        with patch("html_verify_contract.LOCK_SHA", "0" * 64):
            with self.assertRaisesRegex(ValueError, "harness lock differs"):
                gate._verify_legacy_diagnostic(self.bundle, self.root)

        lock_path.write_bytes(lock_path.read_bytes() + b"\n# tampered\n")
        with self.assertRaisesRegex(
            ValueError, "release source is dirty or untracked"
        ):
            gate._verify_legacy_diagnostic(self.bundle, self.root)

    def test_equal_all_three_viewports_pass_with_diagnostic_acceptance_false(self) -> None:
        self.assertEqual(gate._verify_legacy_diagnostic(self.bundle, self.root)["checks"], 60)

    def test_formal_verifier_rejects_legacy_three_viewport_bundle(self) -> None:
        with patch.object(sys, "argv", [
            "verify_html_performance_evidence.py",
            "--repo", str(self.root),
            "--evidence-dir", str(self.bundle),
        ]), patch.object(sys, "stderr", io.StringIO()) as stderr:
            self.assertEqual(gate.main(), 1)
        self.assertIn("formal HTML performance requires all 84 catalog conditions",
                      stderr.getvalue())
