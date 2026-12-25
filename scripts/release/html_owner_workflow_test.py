"""Keep visual, interaction and release preflight checks on the required path."""
from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

from html_workflow_test_support import action, layout


class OwnerWorkflowTest(unittest.TestCase):
    def test_publish_jobs_match_the_owner_registry_and_keep_manual_probes_separate(self) -> None:
        root = Path(__file__).resolve().parents[2]
        action_root = root / "node_modules/katana-render-validation/.github/actions/publish-crates"
        owners = json.loads((action_root / "release-owners.json").read_bytes())
        owner = owners["HiroyukiFuruno/katana-render-html"]
        self.assertCountEqual(owner["checks"], ["html-native.yml", "html-coverage.yml"])
        manual = "html-rendering-diagnostics.yml"
        read = """
            const entries = await Promise.all(process.argv.slice(1).map(async name =>
              [name, Bun.YAML.parse(await Bun.file(name).text())]));
            console.log(JSON.stringify(Object.fromEntries(entries)));
        """
        workflows = json.loads(subprocess.check_output(
            ["bun", "-e", read, *owner["checks"], manual], cwd=root / ".github/workflows",
        ))
        native = workflows["html-native.yml"]["jobs"]
        for name in owner["checks"]:
            self.assertEqual(workflows[name]["on"]["push"]["branches"], ["main"])
        self.assertEqual(set(workflows["html-coverage.yml"]["jobs"]), {"coverage"})
        pull_only = {"verify-performance", "paired-performance", "preflight"}
        self.assertEqual(set(native) - pull_only, {"native", "visual-fidelity", "verify-mac"})
        self.assertCountEqual(
            owner["mergedPrChecks"]["html-native.yml"],
            [native[key].get("name", key) for key in pull_only],
        )
        diagnostics = workflows[manual]
        self.assertEqual(set(diagnostics["on"]), {"workflow_dispatch"})
        dispatch = diagnostics["on"]["workflow_dispatch"]
        self.assertEqual(
            dispatch["inputs"]["macos_font_face_projection"],
            {"description": "Run only the macOS 15 system-ui font-face diagnostic tests",
             "required": False, "type": "boolean", "default": False},
        )
        jobs = diagnostics["jobs"]
        self.assertEqual(set(jobs), {"windows-clipping", "linux-rendering", "macos-font-face-diagnostic"})
        normal_condition = "${{ inputs.macos_font_face_projection != true }}"
        diagnostic_condition = "${{ inputs.macos_font_face_projection == true }}"
        self.assertEqual(jobs["windows-clipping"]["if"], normal_condition)
        self.assertEqual(jobs["linux-rendering"]["if"], normal_condition)
        self.assertEqual(jobs["macos-font-face-diagnostic"]["if"], diagnostic_condition)
        self.assertNotEqual(jobs["windows-clipping"]["if"], diagnostic_condition)
        self.assertNotEqual(jobs["linux-rendering"]["if"], diagnostic_condition)
        self.assertNotEqual(jobs["macos-font-face-diagnostic"]["if"], normal_condition)
        self.assertIn("html_block_overflow::", jobs["windows-clipping"]["steps"][-1]["run"])
        self.assertEqual(jobs["linux-rendering"]["steps"][-1]["uses"], "./.github/actions/html-visual")
        for name in ("windows-clipping", "linux-rendering"):
            self.assertNotIn(
                "Capture Chrome system-ui font selection",
                [step.get("name") for step in jobs[name]["steps"]],
            )
        mac_steps = jobs["macos-font-face-diagnostic"]["steps"]
        mac_names = [step.get("name") for step in mac_steps]
        self.assertIn("Capture Chrome system-ui font selection", mac_names)
        self.assertIn("Project four KRR system-ui font layouts", mac_names)
        self.assertIn("Run the two macOS system-ui font-face diagnostics", mac_names)
        chrome_index = mac_names.index("Capture Chrome system-ui font selection")
        projection_index = mac_names.index("Project four KRR system-ui font layouts")
        strict_index = mac_names.index("Run the two macOS system-ui font-face diagnostics")
        self.assertLess(
            chrome_index,
            projection_index,
        )
        self.assertLess(projection_index, strict_index)
        projection = mac_steps[projection_index]
        self.assertIn("diagnostic_actual_layout_system_ui_font_projection", projection["run"])
        self.assertIn("--exact --color never --nocapture", projection["run"])
        strict_run = mac_steps[strict_index]["run"]
        for case in ("actual_layout_regular_system_ui_matches_coretext_and_sfns_wght", "actual_layout_bold_system_ui_matches_coretext_and_sfns_wght"):
            self.assertIn(case, strict_run)
        for old in ("actual_layout_regular_system_ui_raster_uses_w4_and_latin_sfns", "actual_layout_bold_system_ui_raster_uses_w6_and_latin_sfns"):
            self.assertNotIn(old, strict_run)

    def test_linux_reference_checks_font_advance_before_comparison(self) -> None:
        # 複数行のシェル本体まで照合するため、実際のYAMLを展開する。
        path = Path(__file__).resolve().parents[2] / ".github/actions/html-visual/action.yml"
        parse = "console.log(JSON.stringify(Bun.YAML.parse(await Bun.file(process.argv[1]).text()).runs.steps))"
        steps = json.loads(subprocess.check_output(["bun", "-e", parse, path]))
        by_name = {step.get("name"): step for step in steps}
        browser = by_name["Install Google Chrome for independent HTML reference"]
        fonts = by_name["Check Linux fonts installed by Playwright"]
        advance = by_name["Check vertical glyph positions in the Chrome reference"]
        comparison = by_name["Verify the final table comparison before the catalog"]
        self.assertLess(steps.index(browser), steps.index(fonts))
        self.assertLess(steps.index(fonts), steps.index(advance))
        self.assertLess(steps.index(advance), steps.index(comparison))
        for step in (fonts, advance):
            self.assertNotIn("if", step)
            self.assertNotIn("continue-on-error", step)
        self.assertIn('sha256sum "$font"', fonts["run"])
        self.assertIn('"${observed%% *}" == "$broken"', fonts["run"])
        self.assertIn('echo "FONTCONFIG_FILE=$config" >> "$GITHUB_ENV"', fonts["run"])
        self.assertIn('tests/fixtures/html/aspects/typography.html', advance["run"])
        self.assertIn("y > positions[i]", advance["run"])

    def test_composite_steps_use_supported_action_fields(self) -> None:
        root = Path(__file__).resolve().parents[2]
        paths = sorted((root / ".github/actions").glob("*/action.yml"))
        self.assertIn(root / ".github/actions/html-visual/action.yml", paths)
        # workflow用の部分パーサーでは未知のキーが落ちるため、Action宣言の全項目を読む。
        read_actions = """
            const actions = await Promise.all(process.argv.slice(1).map(async path =>
              Bun.YAML.parse(await Bun.file(path).text()).runs));
            console.log(JSON.stringify(actions));
        """
        declarations = json.loads(subprocess.check_output(["bun", "-e", read_actions, *paths]))
        for path, runs in zip(paths, declarations, strict=True):
            self.assertEqual(runs["using"], "composite")
            self.assertTrue(runs["steps"])
            for step in runs["steps"]:
                with self.subTest(action=path.parent.name, step=step.get("name", step.get("uses"))):
                    common = {"name", "id", "if", "env", "continue-on-error"}
                    self.assertNotEqual("run" in step, "uses" in step)
                    if "run" in step:
                        self.assertTrue(step["shell"])
                        fields = {"run", "shell", "working-directory"}
                    else:
                        fields = {"uses", "with"}
                    self.assertEqual(set(step) - common - fields, set())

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
        self.assertEqual(fidelity["run"], "timeout --kill-after=10s 35m just html-release-fidelity-check")
        self.assertEqual(interactions["run"], "timeout --kill-after=10s 15m just html-interaction-check")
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
