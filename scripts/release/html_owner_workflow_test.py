"""Keep visual, interaction and release preflight checks on the required path."""
from __future__ import annotations

import unittest
from pathlib import Path

from html_workflow_test_support import action, layout


class OwnerWorkflowTest(unittest.TestCase):
    def test_owner_visual_fidelity_and_interaction_are_required_by_preflight(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/html-native.yml").read_text(encoding="utf8")
        self.assertIn("uses: ./.github/actions/html-visual", layout.workflow_job(workflow, "visual-fidelity"))
        job = action("html-visual")
        self.assertIn("python-version-file: .python-version", job)
        self.assertIn("update-environment: false", job)
        self.assertIn("steps.visual-python.outputs.python-path", job)
        self.assertLess(job.index("actions/setup-python@"), job.index("just html-validation-script-tests"))
        steps = layout.workflow_steps(job)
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
        preflight = layout.workflow_job(workflow, "preflight")
        self.assertIn("VISUAL_RESULT: ${{ needs.visual-fidelity.result }}", preflight)
        self.assertIn('test "$VISUAL_RESULT" = success', preflight)

    def test_release_preflight_acquires_before_formal_memory_verification(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/html-native.yml").read_text(encoding="utf8")
        self.assertIn("uses: ./.github/actions/html-release-preflight", layout.workflow_job(workflow, "preflight"))
        job = action("html-release-preflight")
        commands = [line.strip() for line in job.splitlines()
                    if line.strip().startswith("python3 scripts/release/run_html_performance.py")]
        self.assertEqual(commands, [
            "python3 scripts/release/run_html_performance.py --bootstrap verify --acquire-current-producer",
            "python3 scripts/release/run_html_performance.py --bootstrap verify --require-current-memory-policy",
        ])


if __name__ == "__main__":
    unittest.main()
