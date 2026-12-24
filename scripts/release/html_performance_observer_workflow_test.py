"""Verify the fixed observer is mandatory for fresh HTML performance captures."""
from __future__ import annotations

import unittest
from pathlib import Path

from html_workflow_test_support import action, layout


class ObserverWorkflowTest(unittest.TestCase):
    def test_local_performance_evidence_requires_pull_request_and_performance_policy(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/html-native.yml").read_text(encoding="utf8")
        job = layout.workflow_job(workflow, "paired-performance")
        setup = action("html-performance-setup")
        steps = {step.get("name"): step for step in layout.workflow_steps(setup)}
        proof = steps["Verify optional local HTML performance evidence"]
        self.assertEqual(
            proof.get("if"),
            "inputs.lookup == 'true' && github.event_name == 'pull_request'",
        )
        self.assertEqual(proof.get("continue-on-error"), "true")
        proof_text = setup.split("      - name: Verify optional local HTML performance evidence\n", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn(
            'python3 scripts/release/local_html_performance_evidence.py \\\n            --repository "$GITHUB_REPOSITORY" --verify --pr',
            proof_text,
        )
        self.assertIn('if [[ "$POLICY_MODE" == deferred-to-issue-106 ]]; then', proof_text)
        self.assertIn("visual_args+=(--visual)", proof_text)
        self.assertNotIn("--verify-merged-head", proof_text)
        self.assertIn("steps.local_proof.outcome == 'success' && steps.local_proof.outputs.reuse == 'true'", setup)
        report_text = job.split("      - name: Report local HTML performance evidence\n", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn("HTML performance evidence reused from verified maintainer evidence.", report_text)
        visual_report_text = job.split("      - name: Report local HTML visual evidence\n", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn("HTML visual and font evidence reused", visual_report_text)
        self.assertIn("performance review remains open in issue #106", visual_report_text)

    def test_owner_release_tests_run_before_evidence_reuse(self) -> None:
        steps = layout.workflow_steps(action("html-performance-setup"))
        by_name = {step.get("name"): step for step in steps}
        test = by_name["Verify HTML performance evidence regressions"]
        prerequisites = ("Install JavaScript dependencies and validation package", "Set up Python", "Install uv")
        for name in prerequisites:
            self.assertLess(steps.index(by_name[name]), steps.index(test))
        self.assertLess(steps.index(test), steps.index(by_name["Verify optional local HTML performance evidence"]))
        self.assertEqual(test["run"], "python3 scripts/release/run_html_performance.py --bootstrap test")
        self.assertNotIn("if", test)
        self.assertNotIn("continue-on-error", test)

    def test_fresh_capture_uses_verified_pinned_observer_from_release_or_ci(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/html-native.yml").read_text(encoding="utf8")
        job = layout.workflow_job(workflow, "paired-performance")
        setup = action("html-performance-setup")
        run = action("html-performance-capture")
        self.assertLess(job.index("uses: ./.github/actions/html-performance-setup"),
                        job.index("uses: ./.github/actions/html-performance-capture"))
        self.assertIn("mode: ${{ steps.policy.outputs.mode }}", job)
        steps = layout.workflow_steps(setup) + layout.workflow_steps(run)
        by_name = {step.get("name"): step for step in steps}
        for name in ("Install Rust toolchain", "Capture all 84 HTML catalog conditions",
                     "Verify all 84 HTML images and font identities"):
            self.assertNotIn("if", by_name[name])
            self.assertNotIn("continue-on-error", by_name[name])
        for name in ("Verify the fixed performance measurement environment",
                     "Measure all 84 catalog conditions against baseline",
                     "Verify paired performance and RSS nonregression", "Upload immutable paired evidence",
                     "Attest immutable paired performance artifact"):
            self.assertEqual(by_name[name]["if"], "inputs.mode == 'required'")
            self.assertNotIn("continue-on-error", by_name[name])
        self.assertLess(steps.index(by_name["Verify the fixed performance measurement environment"]),
                        steps.index(by_name["Capture all 84 HTML catalog conditions"]))
        observer = by_name["Download and verify font observer"]
        precheck = by_name["Verify catalog font evidence on the three previously rejected conditions"]
        capture = by_name["Capture all 84 HTML catalog conditions"]
        imagemagick = by_name["Install ImageMagick for the macOS browser comparison"]
        self.assertNotIn("if", observer)
        self.assertNotIn("if", precheck)
        self.assertNotIn("if", capture)
        self.assertNotIn("if", imagemagick)
        self.assertEqual(imagemagick["run"], "brew install imagemagick")
        self.assertNotIn("continue-on-error", observer)
        self.assertLess(steps.index(by_name["Set up Python"]), steps.index(observer))
        self.assertLess(steps.index(imagemagick), steps.index(by_name["Verify real interaction state"]))
        self.assertLess(steps.index(observer), steps.index(capture))
        self.assertLess(steps.index(observer), steps.index(precheck))
        self.assertLess(steps.index(precheck), steps.index(capture))
        self.assertNotIn("continue-on-error", precheck)
        measure = by_name["Measure all 84 catalog conditions against baseline"]
        verify = by_name["Verify paired performance and RSS nonregression"]
        upload = by_name["Upload immutable paired evidence"]
        self.assertLess(steps.index(measure), steps.index(verify))
        self.assertLess(steps.index(verify), steps.index(upload))
        self.assertEqual(
            verify["run"],
            "just html-performance-nonregression-check tmp/html-performance-producer/bundle",
        )
        observer_text = run.split("      - name: Download and verify font observer\n", 1)[1].split("\n      - name:", 1)[0]
        capture_text = run.split("      - name: Capture all 84 HTML catalog conditions\n", 1)[1].split("\n      - name:", 1)[0]
        for required in (
            "GH_TOKEN: ${{ github.token }}",
            "set -euo pipefail",
            "mktemp -d",
            "repos/HiroyukiFuruno/katana-render-runtime/releases/assets/702068128",
            "Accept: application/octet-stream",
            "gh run download 44800513985 --repo HiroyukiFuruno/katana-render-runtime",
            '--name krr-font-observer-v0.4.24-92102a2d --dir "$observer_work/staged"',
            'mv "$observer_work/staged/font-observer-macos-arm64.tar.gz" "$archive"',
            "scripts/release/html_performance_observer_unpack.py",
            "--archive-sha256 92102a2dad3ef4c5f50e5581c7f12a2c7b4e291ee3c3a2804299690811e8a86f",
            "--manifest-sha256 74594a04e993c89f969d6b02c42a84fe4a787d818a0bd339d7d96445380ba6dc",
            "executable_sha256=031c93c5e822ffd8d22121bb41ed139fb6fcc4e96f6aa1f43ea31ec36fb9242c",
            '--executable-sha256 "$executable_sha256"',
            'echo "sha256=$executable_sha256" >> "$GITHUB_OUTPUT"',
            '--output-dir "$observer_work/observer"',
        ):
            self.assertIn(required, observer_text)
        self.assertLess(
            observer_text.index("gh run download 44800513985 --repo HiroyukiFuruno/katana-render-runtime"),
            observer_text.index("scripts/release/html_performance_observer_unpack.py"),
        )
        self.assertIn('just html-performance-catalog-captures "$output_root" \'\' \'\'', capture_text)
        self.assertIn('${{ steps.font_observer.outputs.executable }}', capture_text)
        self.assertIn('"${{ steps.font_observer.outputs.sha256 }}" true', capture_text)
        precheck_text = run.split("      - name: Verify catalog font evidence on the three previously rejected conditions\n", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn('"$OBSERVER_EXECUTABLE" "$OBSERVER_SHA256" true "$layout $navigation $table"', precheck_text)
        self.assertIn('if report["testedConditionIds"] != sys.argv[2:]:', precheck_text)
        self.assertIn('if rejections:', precheck_text)
        self.assertIn("|| 'xcode-27'", job)
        self.assertIn("needs: [native, verify-performance]", job)
        self.assertIn("actions: read", job)
        self.assertIn("contents: read", job)
        self.assertNotIn("contents: write", job)
        self.assertIn("attestations: write", job)
        self.assertIn("id-token: write", job)
        self.assertIn("needs: [native, visual-fidelity, paired-performance]", layout.workflow_job(workflow, "preflight"))


if __name__ == "__main__":
    unittest.main()
