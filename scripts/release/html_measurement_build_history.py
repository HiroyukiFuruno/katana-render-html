from __future__ import annotations

import os
import shutil
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import patch

import html_performance_reference as reference
import html_performance_source_materialization as source_materialization
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_guard import GuardFixture


class BuildHistoryTest(GuardFixture):
    def test_standalone_metadata_and_source_mutation_reject_before_guard(self) -> None:
        cases: list[tuple[str, object]] = [("target_directory", str(self.root / "other")),
                                         ("workspace_root", str(self.root)), ("packages", []),
                                         ("packages", [{"manifest_path": str(self.root / "Cargo.toml"), "name": "krr-html-performance-harness"}]),
                                         ("build_directory", str(self.root / "other"))]
        original = dict(self.metadata)
        for field, value in cases:
            self.commands.clear()
            self.metadata = {**original, field: value}
            with self.subTest(field=field), self.assertRaises((ValueError, RuntimeError)):
                self.invoke()
            self.assertEqual(len(self.commands), 1)
        self.metadata = original
        manifest = self.harness / "Cargo.toml"
        with self.assertRaisesRegex(ValueError, "source changed during metadata"):
            self.invoke(mutation=lambda: manifest.write_bytes(b"changed source"))
        self.assertEqual(len(self.commands), 2)

    def test_unapproved_historical_source_is_rejected_before_metadata_and_build(self) -> None:
        selected = reference.ActiveReference("selected", "a" * 40, "b" * 64, "c" * 64, {})
        history = self.root / "tmp/reference"
        binding = self.binding()
        def query(root: Path, args: Sequence[str], input_bytes: bytes | None, text: bool) -> str:
            del root, args, input_bytes, text
            return ""
        with patch.dict(os.environ, self.environment, clear=True), \
             patch.object(shutil, "which", return_value=str(self.cargo)), \
             patch.object(source_materialization, "verify_selected_source",
                          side_effect=ValueError("historical selection rejected")), \
             patch("html_production_build._measurement_command") as command:
            with self.assertRaisesRegex(ValueError, "historical selection rejected"):
                typed_producer.guarded_arm_build(
                    self.root, history / gate.HARNESS_ROOT, "candidate", binding, self.source_records,
                    self.root / "tmp/builds/baseline", historical_source=(history, selected), git_query=query)
        command.assert_not_called()

    def test_historical_build_checks_selected_and_current_locks_before_metadata(self) -> None:
        history = self.root / "tmp/reference"
        records: gate.SourceRecords = {}
        for relative in (gate.HARNESS_ROOT + "Cargo.toml", gate.HARNESS_ROOT + "Cargo.lock",
                         gate.HARNESS_ROOT + "src/main.rs", "Cargo.toml", "src/lib.rs"):
            path = history / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((self.root / relative).read_bytes())
            if relative.endswith("Cargo.lock"):
                path.write_bytes(path.read_bytes() + b"\n# historical\n")
            records[relative] = (gate.sha256(path), path.stat().st_size)
        old = (history / gate.HARNESS_ROOT / "Cargo.lock").read_bytes()
        selection = reference.ActiveReference("selected", "a" * 40, "b" * 64, "c" * 64,
                                              {"lockSha256": gate.sha256(history / gate.HARNESS_ROOT / "Cargo.lock")})
        def query(root: Path, args: Sequence[str], input_bytes: bytes | None, text: bool) -> str:
            self.assertEqual((root, tuple(args), input_bytes, text),
                             (self.root, ("show", selection.source_head + ":" + gate.HARNESS_ROOT + "Cargo.lock"), None, True))
            return old.decode()
        with patch.dict(os.environ, self.environment, clear=True), \
             patch.object(shutil, "which", return_value=str(self.cargo)), \
             patch.object(gate, "LOCK_SHA", self.lock_sha), \
             patch.object(source_materialization, "verify_selected_source", return_value=records), \
             patch("html_production_build._measurement_command", side_effect=RuntimeError("metadata reached")) as command:
            def build(selected: reference.ActiveReference) -> None:
                typed_producer.guarded_arm_build(self.root, history / gate.HARNESS_ROOT, "candidate", self.binding(),
                    self.source_records, self.root / "tmp/builds/baseline", historical_source=(history, selected), git_query=query)
            with self.assertRaisesRegex(RuntimeError, "metadata reached"):
                build(selection)
            command.reset_mock()
            with self.assertRaisesRegex(ValueError, "historical lock pin differs"):
                build(selection._replace(build_pins={"lockSha256": "0" * 64}))
            command.assert_not_called()
            (history / gate.HARNESS_ROOT / "Cargo.lock").write_bytes(old + b"tampered")
            records[gate.HARNESS_ROOT + "Cargo.lock"] = (gate.sha256(history / gate.HARNESS_ROOT / "Cargo.lock"), len(old) + 8)
            with self.assertRaisesRegex(ValueError, "common lock pin differs"):
                build(selection)
            command.assert_not_called()
            (self.harness / "Cargo.lock").write_bytes(old)
            with self.assertRaisesRegex(ValueError, "common lock pin differs"):
                typed_producer.guarded_arm_build(self.root, self.harness, "candidate", self.binding(),
                    self.source_records, self.root / "tmp/builds/current")
            command.assert_not_called()
