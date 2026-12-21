from __future__ import annotations

import json
from pathlib import Path

import html_performance_retained_runs as retention
import verify_html_performance_evidence as gate
from html_measurement_retained_fixture import RetainedFixture


class RetainedCleanupTest(RetainedFixture):
    def test_successive_managed_runs_prune_only_superseded_legacy_stdout(self) -> None:
        legacy = self.root / "tmp/quality/owner"

        def old_bundle(name: str, *, measurement: bool = True) -> tuple[Path, Path, Path]:
            directory = legacy / name / "measurement"
            payload = directory / "bundle/payload/0/stdout.raw"
            payload.parent.mkdir(parents=True)
            payload.write_bytes(b"raw")
            original = directory.with_name("measurement.lifecycle") / "tool-query-1/stdout.raw"
            original.parent.mkdir(parents=True)
            original.write_bytes(b"raw")
            manifest = directory / "bundle/bundle.json"
            manifest.write_text(json.dumps({
                "schema": "krr-html-performance-release-bundle-v1",
                "attempts": [{}] if measurement else [],
                "files": [{"relativePath": "payload/0/stdout.raw", "originalPath": str(original)}],
            }))
            return manifest, payload, original

        active, baseline_copy, baseline_original = old_bundle("active")
        self.mark(gate.sha256(active))
        _, unrelated_copy, unrelated_original = old_bundle("build-only", measurement=False)
        for index in range(3):
            manifest, payload, original = old_bundle(f"superseded-{index}")
            unbundled = original.parent.parent / "unbundled/stdout.raw"
            unbundled.parent.mkdir()
            unbundled.write_bytes(b"raw")
            with retention.managed_output(self.root) as candidate:
                self.seal(candidate, str(index))
            self.assertTrue(manifest.is_file())
            self.assertFalse(any(path.exists() for path in (payload, original, unbundled)))
            self.assertTrue(all(p.is_file() for p in (
                baseline_copy, baseline_original, unrelated_copy, unrelated_original,
            )))
            self.assertEqual(list(self.namespace.iterdir()), [candidate.parent])

    def test_reference_retirement_resumes_only_after_selection_changes(self) -> None:
        old = self.root / "tmp/quality/owner/previous/measurement/bundle"
        old_payload = old / "payload/0/stdout.raw"
        old_payload.parent.mkdir(parents=True)
        old_payload.write_bytes(b"old")
        old_manifest = old / "bundle.json"
        old_manifest.write_text(json.dumps({
            "schema": "krr-html-performance-release-bundle-v1",
            "attempts": [{}] * 84,
            "files": [{"relativePath": "payload/0/stdout.raw", "originalPath": str(old_payload),
                       "sha256": gate.sha256(old_payload)}],
        }))
        old_sha = gate.sha256(old_manifest)
        self.mark(old_sha)
        new = self.root / "tmp/replacement/bundle.json"
        new.parent.mkdir()
        new.write_text(json.dumps({"schema": "krr-html-performance-release-bundle-v1",
                                   "attempts": [{}] * 84, "files": []}))
        new_sha = gate.sha256(new)
        retention.stage_reference_change(self.root, new, new_sha)
        retention.reconcile_reference(self.root)
        self.assertEqual(gate.sha256(old_manifest), old_sha)
        self.assertEqual(old_payload.read_bytes(), b"old")

        retention.stage_reference_change(self.root, new, new_sha)
        self.mark(new_sha)
        missing = new.rename(new.with_suffix(".saved"))
        with self.assertRaisesRegex(ValueError, "replacement reference is missing"):
            retention.reconcile_reference(self.root)
        self.assertEqual(gate.sha256(old_manifest), old_sha)
        missing.rename(new)
        with retention.managed_output(self.root):
            self.assertFalse(old.exists())
        self.assertEqual(retention.reconcile_reference(self.root), new_sha)
        self.assertEqual(gate.sha256(new), new_sha)

    def test_incomplete_previous_run_is_swept_without_touching_foreign_directory(self) -> None:
        self.namespace.mkdir(parents=True)
        stale = self.namespace / ("run-" + "0" * 32)
        foreign = self.namespace / "outside"
        stale.mkdir()
        foreign.mkdir()
        with retention.managed_output(self.root) as candidate:
            self.assertFalse(stale.exists())
            self.seal(candidate, "candidate")
        self.assertEqual(set(self.namespace.iterdir()), {foreign, candidate.parent})

    def test_registers_only_the_marked_baseline_and_copies_its_payload(self) -> None:
        bundle = self.root / "imported"
        bundle.mkdir()
        (bundle / "sample").write_bytes(b"measurement")
        manifest = bundle / "bundle.json"
        manifest.write_text(json.dumps({
            "schema": "krr-html-performance-release-bundle-v1",
            "files": [{"originalPath": "/old-machine/sample", "relativePath": "sample",
                       "sha256": gate.sha256(bundle / "sample")}],
        }))
        with self.assertRaisesRegex(ValueError, "not marked"):
            with retention.managed_output(self.root, baseline=bundle):
                self.fail("an unmarked reference was registered")
        self.mark(gate.sha256(manifest))
        with retention.managed_output(self.root, baseline=bundle) as candidate:
            self.seal(candidate, "candidate")
        (bundle / "sample").unlink()
        retained = set(self.namespace.iterdir()) - {candidate.parent}
        self.assertEqual(len(retained), 1)
        baseline = next(iter(retained)) / "measurement/bundle"
        self.assertEqual((baseline / "sample").read_bytes(), b"measurement")
