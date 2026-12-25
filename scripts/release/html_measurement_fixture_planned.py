from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import verify_html_performance_evidence as gate


class PlannedFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.fixture = self.root / "fixture.html"
        self.fixture.write_text("<p>fixture</p>")
        self.plan = self.root / "plan.json"
        self.plan.write_text("{}")
        self.dom = self.root / "dom.json"
        self.dom.write_text("{}")
        self.row: gate.JsonObject = {"fixture": self.fixture, "fixture_sha256": gate.sha256(self.fixture),
            "plan_pin": {"path": str(self.plan), "sha256": gate.sha256(self.plan)},
            "dom": self.dom, "dom_sha256": gate.sha256(self.dom), "catalog": False}
