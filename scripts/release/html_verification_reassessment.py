from __future__ import annotations

import hashlib
import subprocess
from contextlib import nullcontext
from pathlib import Path
from typing import cast
from unittest.mock import patch

from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture


class ReassessmentTest(MeasurementFixture):
    def test_v4_reviewed_historical_transition_covers_program_sources(self) -> None:
        import html_performance_source_reuse as reuse

        repository = Path(__file__).resolve().parents[2]
        refs = ("ea4f8e2a21432be76e0e8821756a7bfd3a6226e3",
                "a39bd810784a70c3bd34013256a437ad7239c9bd")
        endpoint = "8b2350297690b283986dba957a43061805069b6c"
        paths: set[str] = set()
        for ref in refs:
            changes = subprocess.run(["git", "-C", str(repository), "diff", "--name-only", ref, endpoint,
                                      "--", "Justfile", "scripts"],
                                     check=True, capture_output=True, text=True).stdout.splitlines()
            paths.update(changes)
        paths -= reuse.RELEASE_ONLY_PROGRAMS
        self.assertEqual(paths, set(reuse.V4_REASSESSMENT_PROGRAM_PAIRS) |
                         {"scripts/release/html_performance_source_reuse.py"})
        for path in sorted(paths):
            current = subprocess.run(["git", "-C", str(repository), "show", endpoint + ":" + path],
                                     check=True, capture_output=True).stdout
            for ref in refs:
                old = subprocess.run(["git", "-C", str(repository), "show", ref + ":" + path],
                                     check=True, capture_output=True).stdout
                if old != current:
                    self_source = path == "scripts/release/html_performance_source_reuse.py"
                    with self.subTest(path=path, ref=ref), (
                        patch.object(Path, "read_bytes", return_value=current) if self_source else nullcontext()
                    ):
                        self.assertTrue(reuse.v4_reassessment_program_change(
                            path, old, current, old_mode="100644", new_mode="100644"))

    def test_v4_reassessment_requires_exact_endpoint_and_mode(self) -> None:
        import html_performance_source_reuse as reuse

        path = "scripts/html/performance-history.ts"
        old, current = b"old", b"current"
        def record(value: bytes) -> tuple[str, int]:
            return hashlib.sha256(value).hexdigest(), len(value)
        pairs = {path: frozenset({(record(old), record(current))})}
        with patch.object(reuse, "V4_REASSESSMENT_PROGRAM_PAIRS", pairs):
            self.assertTrue(reuse.v4_reassessment_program_change(
                path, old, current, old_mode="100644", new_mode="100644"))
            for changed_path, before, after, mode in (
                (path, old + b" ", current, "100644"), (path, old, current + b" ", "100644"),
                (path, old, current, "100755"), ("scripts/unknown.ts", old, current, "100644"),
            ):
                with self.subTest(path=changed_path, mode=mode):
                    self.assertFalse(reuse.v4_reassessment_program_change(
                        changed_path, before, after, old_mode="100644", new_mode=mode))

    def test_v3_reassessment_program_binding_rejects_unknown_bytes_and_modes(self) -> None:
        import html_performance_source_reuse as reuse

        path = "scripts/release/produce_html_performance_evidence.py"
        old = b"def measure():\n    return 1\ndef produce():\n    return 1\n"
        new = b"def measure():\n    return 1\ndef produce():\n    return 2\n"
        def record(value: bytes) -> tuple[str, int]:
            return hashlib.sha256(value).hexdigest(), len(value)
        with patch.object(reuse, "V3_REASSESSMENT_PROGRAM_PAIRS", {path: (record(old), record(new))}):
            self.assertTrue(reuse.v3_reassessment_program_change(
                path, old, new, old_mode="100644", new_mode="100644"))
            self.assertFalse(reuse.v3_reassessment_program_change(
                "scripts/unknown.py", old, new, old_mode="100644", new_mode="100644"))
            self.assertFalse(reuse.v3_reassessment_program_change(
                path, old, new + b" ", old_mode="100644", new_mode="100644"))
            self.assertFalse(reuse.v3_reassessment_program_change(
                path, old, new, old_mode="100644", new_mode="100755"))
        changed_measurement = new.replace(b"return 1", b"return 3")
        with patch.object(reuse, "V3_REASSESSMENT_PROGRAM_PAIRS", {path: (record(old), record(changed_measurement))}):
            self.assertFalse(reuse.v3_reassessment_program_change(
                path, old, changed_measurement, old_mode="100644", new_mode="100644"))

    def test_program_transport_binds_two_versions_to_one_source_path(self) -> None:
        import html_performance_epoch_reuse as epoch

        name = "scripts/release/produce_html_performance_evidence.py"
        old = self.add_file(str(self.root / name), "programs/old.py", b"old collector\n")
        current_sha = hashlib.sha256(b"current collector\n").hexdigest()
        current = self.add_file(str(self.root / "tmp/html-performance-programs" / current_sha / name),
                                "programs/current.py", b"current collector\n")
        self.save_transport()
        bundle = gate.Bundle(self.bundle)
        old_records = {name: (str(old["sha256"]), len(b"old collector\n"))}
        current_records = {name: (str(current["sha256"]), len(b"current collector\n"))}
        self.assertEqual(epoch._program_pins(bundle, self.root, {}, {name: old},
                                            program_records=old_records)[name],
                         (old["path"], old["sha256"]))
        self.assertEqual(epoch._program_pins(bundle, self.root, {}, {name: current},
                                            program_records=current_records)[name],
                         (current["path"], current["sha256"]))
        tool: JsonObject = {"environmentSha256": "a" * 64, "platform": "fixture", "cpuCount": 4}
        common = {"workers": self.binary_refs, "inputs": {"plan": self.plan_pin},
                  "resources": {}, "fonts": {}, "tool_context": tool}
        old_declared = cast(epoch.DeclaredEpochInputs, {**common, "programs": {name: old}})
        new_declared = cast(epoch.DeclaredEpochInputs, {**common, "programs": {name: current}})
        with self.assertRaises(ValueError):
            epoch.compare_declared_inputs(bundle, old_declared, bundle, new_declared)
        epoch.compare_declared_inputs(bundle, old_declared, bundle, new_declared,
                                      program_changes=frozenset({name}))
        self.assertNotEqual(old_declared["programs"][name], new_declared["programs"][name])
        with self.assertRaises(ValueError):
            epoch._program_pins(bundle, self.root, {}, {name: current}, program_records=old_records)
        with self.assertRaises(ValueError):
            epoch._program_pins(bundle, self.root, {}, {"scripts/release/other.py": current},
                                program_records=current_records)
        bundle.file(current).write_bytes(b"tampered collector\n")
        with self.assertRaises(ValueError):
            epoch._program_pins(bundle, self.root, {}, {name: current}, program_records=current_records)
