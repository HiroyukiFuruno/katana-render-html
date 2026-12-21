from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import html_performance_frozen_binary as binary_freeze
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_capacity import CapacityFixture


class GuardFixture(CapacityFixture):
    def invoke(self, arm: str = "baseline", mutation: Callable[[], object] | None = None,
               guard_exit: int = 0, admission_exit: int = 0) -> None:
        binding = self.binding()
        def execute(argv: list[str], *, cwd: Path, env: dict[str, str], role: typed_producer.MeasurementRole, log_directory: Path,
                    check: bool = True, lifecycle_sink: Callable[[Path], None] | None = None) -> subprocess.CompletedProcess[str] | subprocess.CompletedProcess[bytes]:
            self.commands.append(argv)
            self.environments.append(env)
            if argv[1] == "metadata":
                if mutation is not None:
                    mutation()
                return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(self.metadata).encode(), stderr=b"metadata stderr\n")
            if argv[-1] == "-vV":
                tool = "cargo" if Path(argv[0]) == self.cargo else "rustc"
                return subprocess.CompletedProcess(argv, 0, stdout=f"{tool} 1.90.0\n".encode(), stderr=b"")
            if argv[-1] == "--require-capacity":
                if check and admission_exit:
                    raise subprocess.CalledProcessError(admission_exit, argv)
                return subprocess.CompletedProcess(argv, admission_exit, stdout=b"", stderr=b"")
            if lifecycle_sink is not None:
                log_directory.mkdir(parents=True, exist_ok=True)
                lifecycle = log_directory / "build-lifecycle.json"
                lifecycle.write_text("{}")
                lifecycle_sink(lifecycle)
            stdout = b"macro output preserved\n" + b"\n".join(json.dumps(event).encode() for event in self.arm_events(arm))
            return subprocess.CompletedProcess(argv, guard_exit, stdout=stdout, stderr=b'{"guard":"report"}\nCargo stderr\n')
        # fake Cargo単体では出力fixtureだけを置き、実FD安全性は別classで検証する。
        def frozen_fixture(source: Path, destination: Path) -> str:
            self.assertEqual(source, self.target / "release/krr-html-performance-harness")
            destination.parent.mkdir(parents=True)
            destination.write_bytes(b"unit binary")
            return gate.sha256(destination)
        with patch.dict(os.environ, self.environment, clear=True), \
                patch.object(binary_freeze, "freeze_binary", side_effect=frozen_fixture), \
                patch.object(shutil, "which", return_value=str(self.cargo)), \
                patch.object(gate, "LOCK_SHA", self.lock_sha), \
                patch("html_verify_build_plan.LOCK_SHA", self.lock_sha), \
                patch("html_production_commands._measurement_command", side_effect=execute), \
                patch("html_production_build._measurement_command", side_effect=execute):
            typed_producer.guarded_arm_build(self.root, self.harness, arm, binding, self.source_records,
                                           self.root / "tmp/builds" / arm)
