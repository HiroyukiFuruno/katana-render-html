from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate


class ExecutionFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.worker = self.root / "worker"
        self.worker.write_text("#!/bin/sh\nprintf 'sample'\n")
        self.worker.chmod(0o755)
        self.environment = {"PATH": os.environ.get("PATH", ""), "PRIVATE_VALUE": "do-not-export"}
        self.environment.update({key: "metadata-value" for key in producer.WORKER_METADATA_KEYS})

    def invoke(self, *, capture: bool = True) -> tuple[list[gate.JsonObject], list[Path]]:
        observations: list[gate.JsonObject] = []
        lifecycles: list[Path] = []
        if capture:
            producer._measurement_command([str(self.worker)], role="worker", log_directory=self.root / "logs",
                cwd=self.root, env=self.environment, lifecycle_sink=lifecycles.append,
                runtime_execution_sink=observations.append)
        else:
            producer._measurement_command([str(self.worker)], role="worker", log_directory=self.root / "logs",
                cwd=self.root, env=self.environment, lifecycle_sink=lifecycles.append)
        return observations, lifecycles
