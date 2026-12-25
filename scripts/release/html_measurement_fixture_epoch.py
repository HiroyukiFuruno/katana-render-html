from __future__ import annotations

import os
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import Mock, patch

import html_performance_epoch_reuse as epoch_reuse
import html_performance_remote_evidence as remote_evidence
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate


class EpochFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.candidate: gate.JsonObject = {"path": str(self.root / "candidate"), "sha256": "a" * 64}
        self.baseline: gate.JsonObject = {"path": str(self.root / "baseline"), "sha256": "b" * 64}
        self.source: gate.JsonObject = {"path": str(self.root / "fixed-source"), "sha256": "c" * 64}
        self.snapshot: gate.JsonObject = {"path": str(self.root / "snapshot"), "sha256": "d" * 64}
        self.fixed = remote_evidence.FixedEpochCandidateOrigin(
            "e" * 40, "a" * 64, "d" * 64, "f" * 64, "1" * 64, "2" * 64, "3" * 64,
        )
        self.live: gate.JsonObject = {"schema": "krr-html-performance-live-source-observation-v1",
                                      "root": str(self.root), "dirty": True}

    def run_context(self, *, bad_candidate: bool = False,
                    changed_checkout: bool = False, invalid_origin: bool = False,
                    invalid_worker: bool = False) -> typed_producer.EpochContextSnapshot:
        base_environment = {"PATH": os.environ.get("PATH", "")}
        origin: typed_producer.FixedEpochContextInput = {
            "directory": self.root / "bundle", "manifest_sha256": "4" * 64,
            "artifact_path": str(self.root / "artifact"), "artifact_sha256": "1" * 64,
            "head": "e" * 40, "workers": {"baseline": self.baseline,
                "candidate": self.baseline if bad_candidate else self.candidate},
        }
        artifact: gate.JsonObject = {"path": origin["artifact_path"], "sha256": origin["artifact_sha256"]}
        bundle = Mock()
        bundle.relative_reference.return_value = artifact
        bundle.json.return_value = {"sourceBeforeRef": self.source, "sourceSnapshotRef": self.snapshot,
                                    "frozenBinary": self.candidate}
        live_end = {**self.live, "head": "changed"} if changed_checkout else self.live
        def tool(args: Sequence[str], **_kwargs: object) -> str:
            return args[0] + " version"
        with patch.dict(os.environ, base_environment, clear=True), \
             patch.object(remote_evidence, "validate_fixed_epoch_candidate_origin",
                          side_effect=ValueError("origin invalid") if invalid_origin else None,
                          return_value=self.fixed), \
             patch.object(gate, "Bundle", return_value=bundle), \
             patch.object(gate, "sha256", return_value=self.fixed.lock_sha256), \
             patch("html_production_epoch_context._pinned_file"), \
             patch("html_production_context.source", side_effect=AssertionError("legacy source called")), \
             patch("html_production_epoch_context._live_checkout", side_effect=[self.live, live_end]), \
             patch("html_production_epoch_context.inventory", return_value={"files": []}), \
             patch("html_production_epoch_context.command", side_effect=tool), \
             patch.object(epoch_reuse, "observe_system_only_worker",
                          side_effect=ValueError("worker invalid") if invalid_worker else None,
                          return_value={"schema": "krr-html-system-only-worker-observation-v1"}):
            return producer.context(self.root, self.root / "target", [], self.root / "logs",
                                    epoch_origin=origin)
