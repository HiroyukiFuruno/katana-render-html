from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_contracts import ExpectedPerformance
from html_production_pins import FilePin


@dataclass(slots=True)
class CompletedConditions:
    expected_all: list[tuple[Path, ExpectedPerformance, gate.JsonObject, FilePin]] = field(default_factory=list)
    completed_rows: list[gate.JsonObject] = field(default_factory=list)
    checkpoint_pins: list[FilePin] = field(default_factory=list)
    worker_attempt_pins: list[FilePin] = field(default_factory=list)
    retention_transport_pins: list[FilePin] = field(default_factory=list)
    retention_diagnostics: list[gate.JsonObject] = field(default_factory=list)
