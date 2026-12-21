from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

import verify_html_performance_evidence as gate
from html_production_pins import FilePin


class ConditionWorkerCollection(NamedTuple):
    order: list[gate.JsonObject]
    reports: list[Path]
    report_pins: list[FilePin]
    failures: list[gate.JsonObject]
    worker_attempt_pins: list[FilePin]
    actual_phase_records: int


class CompletedWorkerPair(NamedTuple):
    order: gate.JsonObject
    report: FilePin
    report_path: Path
    attempts: tuple[FilePin, ...]


class IncompleteWorkerPair(NamedTuple):
    order: gate.JsonObject
    report: FilePin
    samples: list[gate.JsonObject]
