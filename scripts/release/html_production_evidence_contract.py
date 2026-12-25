from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_completed import CompletedConditions
from html_production_contracts import ExpectedPerformance
from html_production_pins import FilePin
from html_production_provenance_types import ContextSnapshot, EpochContextSnapshot


@dataclass(frozen=True, slots=True)
class BatchResult:
    batch_failure: BaseException | None
    completed: CompletedConditions
    host_load_skipped_ids: set[str]
    interrupted_condition: tuple[Path, ExpectedPerformance, gate.JsonObject, FilePin, FilePin | None] | None
    prior_partial_pin: FilePin | None


@dataclass(frozen=True, slots=True)
class EndContext:
    after_context: ContextSnapshot | EpochContextSnapshot
    end_pin: FilePin
    source_end: FilePin
    fixed_pair: gate.JsonObject | None
    flags: dict[str, bool]


@dataclass(frozen=True, slots=True)
class TransportInputs:
    refs: list[FilePin]
    checkout_sources: list[tuple[str, gate.SourceRecords]]


@dataclass(frozen=True, slots=True)
class AttemptManifest:
    partial_condition_pin: FilePin | None
    transport_attempts: list[dict[str, FilePin]]


@dataclass(frozen=True, slots=True)
class TransportBundle:
    bundle: Path
