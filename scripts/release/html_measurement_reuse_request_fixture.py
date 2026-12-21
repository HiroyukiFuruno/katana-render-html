from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import html_performance_source_reuse_cli as cli


class ReuseRequestFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.tmp = self.root / "tmp"
        self.tmp.mkdir()
        self.measured = self.tmp / "measured"
        self.current = self.tmp / "current"
        self.measured.mkdir()
        self.current.mkdir()
        self.output = self.tmp / "request.json"
        self.request: cli.ReuseRequest = {
            "schema": cli.SCHEMA,
            "measuredDir": str(self.measured),
            "measuredManifestSha256": "a" * 64,
            "currentBuildDir": str(self.current),
            "currentBuildManifestSha256": "b" * 64,
            "currentBuildArtifactPath": "build/proof.json",
            "currentBuildArtifactSha256": "c" * 64,
        }
