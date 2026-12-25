from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

import verify_html_performance_evidence as gate
from html_production_capacity_api import (
    LOCAL_CAPACITY_BASELINE,
    REFERENCE_FACTOR,
    _capacity_records,
    load_shared_capacity_module,
)
from html_production_pins import FilePin, _pinned_file, _pinned_json

HISTORICAL_CAPACITY_BASELINE = 2_363_047_936
PROTECTED_REGISTRY_SCHEMA = "krr-protected-refs-successor-v1"


class CapacityBinding(NamedTuple):
    document: Path
    document_sha256: str
    state: Path
    state_sha256: str
    registry: Path
    registry_sha256: str
    references: tuple[str, ...]


def capacity_transport_refs(binding: CapacityBinding) -> list[FilePin]:
    return [
        {"path": str(binding.document), "sha256": binding.document_sha256},
        {"path": str(binding.state), "sha256": binding.state_sha256},
        {"path": str(binding.registry), "sha256": binding.registry_sha256},
    ]


def load_capacity_binding(root: Path, document: Path, checksum: str, *,
                          reader: gate.FileReader | None = None) -> CapacityBinding:
    capacity = load_shared_capacity_module("cargo_capacity_guard")
    protected_identity = _capacity_records.protected_identity

    def payload(path: Path, sha256: str) -> Path:
        if reader is None:
            _pinned_file(path, sha256)
            return path
        return reader.file({"path": str(path), "sha256": sha256})

    value = _pinned_json(payload(document, checksum), checksum)
    gate.require(value.get("schema") == "krr-html-performance-capacity-binding-v1", "capacity binding schema differs")
    state_ref = gate._object(value["state"], "capacity state pin")
    registry_ref = gate._object(value["protectedRegistry"], "protected registry pin")
    state = Path(gate._text(state_ref["path"], "capacity state path"))
    state_sha = gate._text(state_ref["sha256"], "capacity state SHA256")
    registry = Path(gate._text(registry_ref["path"], "protected registry path"))
    registry_sha = gate._text(registry_ref["sha256"], "protected registry SHA256")
    saved = capacity.load_state(payload(state, state_sha), state_sha)
    gate.require(saved.get("target") == str(root / "target") and saved.get("metric") == capacity.CAPACITY_METRIC,
                 "capacity state target/metric differs")
    gate.require(gate._integer(saved["metric_version"], "capacity metric version") == capacity.CAPACITY_METRIC_VERSION,
                 "capacity metric version differs")
    baseline = gate._integer(saved["baseline_bytes"], "capacity baseline")
    historical = reader is not None and baseline == HISTORICAL_CAPACITY_BASELINE
    gate.require((baseline == LOCAL_CAPACITY_BASELINE or historical)
                 and gate._numeric(saved["factor"], "capacity factor") == REFERENCE_FACTOR,
                 "fixed capacity baseline/factor differs")
    registry_value = _pinned_json(payload(registry, registry_sha), registry_sha)
    gate.require(set(registry_value) == {"schema", "physicalRefCount", "refs"},
                 "protected registry fields differ")
    gate.require(registry_value["schema"] == PROTECTED_REGISTRY_SCHEMA,
                 "protected registry schema differs")
    physical_count = gate._integer(registry_value["physicalRefCount"], "protected reference count")
    records = gate._objects(registry_value["refs"], "protected references")
    gate.require(physical_count > 0 and physical_count == len(records),
                 "protected reference count differs from registry records")
    references: list[str] = []
    physical_identities: list[tuple[int, int]] = []
    for record in records:
        validated = protected_identity(record)
        path = Path(gate._text(validated["path"], "protected reference path"))
        references.append(str(path))
        physical_identities.append((gate._integer(validated["dev"], "protected dev"),
                                    gate._integer(validated["ino"], "protected ino")))
    gate.require(len(set(references)) == len(records),
                 "protected reference paths are not unique")
    gate.require(len(set(physical_identities)) == len(records),
                 "protected reference physical identities are not unique")
    return CapacityBinding(document, checksum, state, state_sha, registry, registry_sha, tuple(references))
