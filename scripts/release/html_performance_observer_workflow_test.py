"""Verify the fixed observer is mandatory for fresh HTML performance captures."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SHARED_RELEASE = (
    Path(__file__).resolve().parents[2] / "node_modules/katana-render-validation/scripts/release"
)
if str(_SHARED_RELEASE) not in sys.path:
    sys.path.insert(0, str(_SHARED_RELEASE))

from workflow_contract_layout import workflow_job, workflow_steps


class ObserverWorkflowTest(unittest.TestCase):
    def test_local_performance_evidence_requires_pull_request_and_performance_policy(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/html-native.yml").read_text(encoding="utf8")
        job = workflow_job(workflow, "paired-performance")
        steps = {step.get("name"): step for step in workflow_steps(job)}
        proof = steps["Verify optional local HTML performance evidence"]
        self.assertEqual(
            proof.get("if"),
            "github.event_name == 'pull_request'",
        )
        self.assertEqual(proof.get("continue-on-error"), "true")
        proof_text = job.split("      - name: Verify optional local HTML performance evidence\n", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn(
            'python3 scripts/release/local_html_performance_evidence.py \\\n            --repository "$GITHUB_REPOSITORY" --verify --pr',
            proof_text,
        )
        self.assertIn('if [[ "$POLICY_MODE" == deferred-to-issue-106 ]]; then', proof_text)
        self.assertIn("visual_args+=(--visual)", proof_text)
        self.assertNotIn("--verify-merged-head", proof_text)
        fallback = "steps.local_proof.outcome != 'success' || steps.local_proof.outputs.reuse != 'true'"
        self.assertEqual(
            steps["Verify all 84 HTML images and font identities"]["if"],
            fallback,
        )
        self.assertEqual(steps["Capture all 84 HTML catalog conditions"]["if"], fallback)
        report_text = job.split("      - name: Report local HTML performance evidence\n", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn("HTML performance evidence reused from verified maintainer evidence.", report_text)
        visual_report_text = job.split("      - name: Report local HTML visual evidence\n", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn("HTML visual and font evidence reused", visual_report_text)
        self.assertIn("performance remains deferred to issue #106", visual_report_text)

    def test_owner_release_tests_run_before_evidence_reuse(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/html-native.yml").read_text(encoding="utf8")
        steps = workflow_steps(workflow_job(workflow, "paired-performance"))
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
        job = workflow_job(workflow, "paired-performance")
        steps = workflow_steps(job)
        by_name = {step.get("name"): step for step in steps}
        fallback = "steps.local_proof.outcome != 'success' || steps.local_proof.outputs.reuse != 'true'"
        observer = by_name["Download and verify font observer"]
        precheck = by_name["Verify catalog font evidence on the three previously rejected conditions"]
        capture = by_name["Capture all 84 HTML catalog conditions"]
        imagemagick = by_name["Install ImageMagick for the macOS browser comparison"]
        self.assertEqual(observer.get("if"), fallback)
        self.assertEqual(precheck.get("if"), fallback)
        self.assertEqual(capture.get("if"), fallback)
        self.assertEqual(imagemagick.get("if"), fallback)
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
        observer_text = job.split("      - name: Download and verify font observer\n", 1)[1].split("\n      - name:", 1)[0]
        capture_text = job.split("      - name: Capture all 84 HTML catalog conditions\n", 1)[1].split("\n      - name:", 1)[0]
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
        precheck_text = job.split("      - name: Verify catalog font evidence on the three previously rejected conditions\n", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn('"$OBSERVER_EXECUTABLE" "$OBSERVER_SHA256" true "$layout $navigation $table"', precheck_text)
        self.assertIn('if report["testedConditionIds"] != sys.argv[2:]:', precheck_text)
        self.assertIn('if rejections:', precheck_text)
        self.assertIn("&& 'macos-26' || 'xcode-27' }}", job)
        self.assertIn("needs: [native, performance-proof-routing]", job)
        self.assertIn("actions: read", job)
        self.assertIn("contents: read", job)
        self.assertNotIn("contents: write", job)
        self.assertIn("attestations: write", job)
        self.assertIn("id-token: write", job)
        self.assertIn("needs: [native, visual-fidelity, paired-performance]", workflow_job(workflow, "preflight"))

    def test_only_current_verified_proof_selects_the_reuse_runner(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/html-native.yml").read_text(encoding="utf8")
        router = workflow_job(workflow, "performance-proof-routing")
        paired = workflow_job(workflow, "paired-performance")
        condition = (
            "needs.performance-proof-routing.result == 'success' && "
            "needs.performance-proof-routing.outputs.reuse == 'true'"
        )
        self.assertIn("runs-on: macos-26", router)
        self.assertIn("continue-on-error: true", router)
        self.assertIn("reuse: ${{ steps.local_proof.outputs.reuse }}", router)
        self.assertNotIn(": write", router)
        self.assertIn(
            "runs-on: ${{ " + condition + " && 'macos-26' || 'xcode-27' }}", paired,
        )
        self.assertIn("!cancelled() && needs.native.result == 'success'", paired)
        route_steps = {step.get("name"): step for step in workflow_steps(router)}
        steps = {step.get("name"): step for step in workflow_steps(paired)}
        proof_name = "Verify optional local HTML performance evidence"
        guard_name = "Require the routed local evidence to remain valid"
        self.assertEqual(route_steps[proof_name], steps[proof_name])
        self.assertEqual(steps[guard_name]["if"], condition)
        self.assertNotIn("continue-on-error", steps[guard_name])
        self.assertEqual(
            steps[guard_name]["run"],
            'test "$PROOF_OUTCOME" = success && test "$CURRENT_REUSE" = true',
        )
        order = list(steps)
        self.assertLess(order.index(proof_name), order.index(guard_name))
        self.assertLess(order.index(guard_name), order.index("Install Rust toolchain"))

    def test_owner_visual_fidelity_and_interaction_are_required_by_preflight(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/html-native.yml").read_text(encoding="utf8")
        job = workflow_job(workflow, "visual-fidelity")
        self.assertIn("python-version-file: .python-version", job)
        self.assertIn("update-environment: false", job)
        self.assertIn("steps.visual-python.outputs.python-path", job)
        self.assertLess(job.index("actions/setup-python@"), job.index("just html-validation-script-tests"))
        steps = workflow_steps(job)
        by_name = {step.get("name"): step for step in steps}
        dependencies = by_name["Fetch locked Rust dependencies before validation"]
        scripts = by_name["Verify HTML validation scripts"]
        probe = by_name["Verify the final table comparison before the catalog"]
        fidelity = by_name["Compare HTML against Chrome for the authorized release phase"]
        interactions = by_name["Compare HTML interactions against Chrome"]
        self.assertEqual(dependencies["run"], "cargo fetch --locked")
        self.assertEqual(scripts["run"], "just html-validation-script-tests")
        self.assertEqual(fidelity["run"], "just html-release-fidelity-check")
        self.assertEqual(interactions["run"], "just html-interaction-check")
        self.assertLess(steps.index(dependencies), steps.index(scripts))
        self.assertLess(steps.index(scripts), steps.index(probe))
        self.assertLess(steps.index(probe), steps.index(fidelity))
        self.assertLess(steps.index(fidelity), steps.index(interactions))
        for step in (dependencies, scripts, probe, fidelity, interactions):
            self.assertNotIn("continue-on-error", step)
        probe_text = job.split("      - name: Verify the final table comparison before the catalog\n", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn("tests/fixtures/html/aspects/table.html --viewport 620x900", probe_text)
        self.assertIn("--phase final --min-score 99", probe_text)
        recipes = (root / "scripts/html/fidelity.just").read_text(encoding="utf8")
        final = recipes.split("html-fidelity-check-owned run_root='':\n", 1)[1].split("\n\n", 1)[0]
        self.assertIn('base="${root:-tmp/html-fidelity}"', final)
        self.assertIn('--min-score 99 --output "$base"', final)
        self.assertIn("\n            tmp/html-fidelity\n", job)
        self.assertIn("!tmp/html-fidelity/**/toc-test-build.jsonl", job)
        comparison_evidence = job.split("      - name: Upload HTML comparison evidence\n", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn("steps.visual-probe.outputs.directory != ''", comparison_evidence)
        self.assertIn("steps.visual-catalog.outcome == 'failure'", comparison_evidence)
        evidence = by_name["Upload HTML interaction evidence"]
        self.assertLess(steps.index(interactions), steps.index(evidence))
        self.assertEqual(
            evidence["if"],
            "always() && (steps.visual-interaction.outcome == 'success' || steps.visual-interaction.outcome == 'failure')",
        )
        self.assertIn("tmp/html-interaction-suite", job)
        preflight = workflow_job(workflow, "preflight")
        self.assertIn("VISUAL_RESULT: ${{ needs.visual-fidelity.result }}", preflight)
        self.assertIn('test "$VISUAL_RESULT" = success', preflight)

    def test_release_preflight_acquires_before_formal_memory_verification(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/html-native.yml").read_text(encoding="utf8")
        job = workflow_job(workflow, "preflight")
        commands = [line.strip() for line in job.splitlines()
                    if line.strip().startswith("python3 scripts/release/run_html_performance.py")]
        self.assertEqual(commands, [
            "python3 scripts/release/run_html_performance.py --bootstrap verify --acquire-current-producer",
            "python3 scripts/release/run_html_performance.py --bootstrap verify --require-current-memory-policy",
        ])


if __name__ == "__main__":
    unittest.main()
