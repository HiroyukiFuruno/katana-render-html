from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

import verify_html_performance_evidence as gate
from html_production_capacity import CapacityBinding
from html_production_capacity_api import (
    LOCAL_CAPACITY_BASELINE,
    LOCAL_CAPACITY_THRESHOLD,
    REFERENCE_FACTOR,
)
from html_production_encoding import encoded, write
from html_production_pins import FilePin, SourceFile
from html_production_provenance_types import FixedEpochContextInput
from html_production_resume_context import (
    _resume_fixed_source_pins,
    _resume_legacy_source_before,
)


def source(root: Path, *, git_query: gate.GitQuery | None = None) -> gate.JsonObject:
    gate.require_no_git_replacements(root, git_query=git_query)
    gate.require(not gate.git(root, "status", "--porcelain=v1", "--untracked-files=all", git_query=git_query), "clean committed source required before measurement")
    rows: list[SourceFile] = [{"path": str(root / name), "sha256": checksum, "size": size} for name, (checksum, size) in sorted(gate.committed_records(root, git_query=git_query).items())]
    index_path = Path(gate.git(root, "rev-parse", "--git-path", "index", git_query=git_query).strip())
    if not index_path.is_absolute():
        index_path = root / index_path
    payload: gate.JsonObject = {"schema": "krr-native-build-source-inventory-v1", "sourceManifestSchema": "krr-native-build-source-manifest-v1", "root": str(root), "head": gate.git(root, "rev-parse", "HEAD", git_query=git_query).strip(), "index": {"sha256": gate.sha256(index_path)}, "files": rows, "trackedPaths": [row["path"] for row in rows], "untrackedPaths": [], "missingTrackedPaths": [], "stableEndpoints": True}
    payload["inventoryDigest"] = hashlib.sha256(encoded(payload)).hexdigest()
    gate.current_source(root, payload, git_query=git_query)
    gate.require_no_git_replacements(root, git_query=git_query)
    return payload


class BuildSourceInputs(NamedTuple):
    source_before: FilePin
    capacity_input: FilePin
    snapshot: FilePin
    source_records: gate.SourceRecords


class FreshReferenceInputs(NamedTuple):
    source_root: Path
    source_before: FilePin
    snapshot: FilePin
    materialization: FilePin


def write_build_source_inputs(root: Path, output: Path, initial: gate.JsonObject,
                              binding: CapacityBinding, *, git_query: gate.GitQuery | None = None,
                              extra_capacity_inputs: Mapping[str, FilePin] | None = None,
                              fixed_resume: tuple[gate.Bundle, gate.JsonObject, FixedEpochContextInput] | None = None,
                              legacy_resume: tuple[gate.Bundle, gate.JsonObject] | None = None,
                              ) -> BuildSourceInputs:
    if fixed_resume is not None:
        resume_bundle, resume_receipt, origin = fixed_resume
        source_before, _ = _resume_fixed_source_pins(root, resume_bundle, resume_receipt, origin,
                                                     git_query=git_query)
        gate.require(resume_bundle.json(source_before) == initial, "fixed initial source differs")
    elif legacy_resume is not None:
        source_before = _resume_legacy_source_before(*legacy_resume, initial)
    else:
        source_before = write(output / "source-before.json", initial)
    capacity_input_value: gate.JsonObject = {
        "sourceBeforeRef": source_before,
        "bindingRef": {"path": str(binding.document), "sha256": binding.document_sha256},
        "stateRef": {"path": str(binding.state), "sha256": binding.state_sha256},
        "protectedRegistryRef": {"path": str(binding.registry), "sha256": binding.registry_sha256},
        "protectedReferenceCount": len(binding.references), "target": str(root / "target"),
        "baselineBytes": LOCAL_CAPACITY_BASELINE, "factor": REFERENCE_FACTOR, "thresholdBytes": LOCAL_CAPACITY_THRESHOLD,
    }
    if extra_capacity_inputs is not None:
        capacity_input_value.update(extra_capacity_inputs)
    capacity_input = write(output / "capacity-inputs.json", capacity_input_value)
    if fixed_resume is not None:
        resume_bundle, resume_receipt, origin = fixed_resume
        _, snapshot = _resume_fixed_source_pins(root, resume_bundle, resume_receipt, origin,
                                                git_query=git_query)
        source_records = gate.committed_records(root, origin["head"], git_query=git_query)
    else:
        snapshot_rows = [{**row, "path": str(Path(gate._text(row["path"], "source path")).relative_to(root))}
                         for row in gate._objects(initial["files"], "source files")]
        snapshot = write(output / "shared-source-snapshot.json", {
            "records": snapshot_rows,
            "digest": hashlib.sha256(encoded(snapshot_rows)).hexdigest(),
        })
        source_records = gate.current_source(root, initial, git_query=git_query)
    return BuildSourceInputs(source_before, capacity_input, snapshot, source_records)
