from __future__ import annotations

import hashlib
from pathlib import Path

import html_performance_reference as reference
import verify_html_performance_evidence as gate
from html_production_encoding import encoded, write
from html_production_pins import FilePin
from html_production_receipts import _receipt_file_pin
from html_production_source import FreshReferenceInputs


def create_fresh_reference_inputs(root: Path, output: Path, selected: reference.ActiveReference,
                                  controller_source: FilePin, *,
                                  git_query: gate.GitQuery | None) -> FreshReferenceInputs:
    from html_performance_source_materialization import (
        create_selected_source_proof,
        materialize,
    )

    source_root = output.parent / f"{output.name}.reference-source"
    records = materialize(root, source_root, selected.source_head, git_query=git_query)
    controller_pin = {"path": controller_source["path"], "sha256": controller_source["sha256"]}
    proof = create_selected_source_proof(root, source_root, selected, controller_pin,
                                         git_query=git_query)
    materialization = write(output / "reference-source-proof.json", proof)
    rows = [{"path": name, "sha256": checksum, "size": size}
            for name, (checksum, size) in sorted(records.items())]
    snapshot = write(output / "reference-source-snapshot.json", {
        "records": rows, "digest": hashlib.sha256(encoded(rows)).hexdigest()})
    absolute_rows = [{"path": str(source_root / name), "sha256": checksum, "size": size}
                     for name, (checksum, size) in sorted(records.items())]
    source_before = write(output / "reference-source-before.json", {
        "schema": "krr-native-build-source-inventory-v1",
        "sourceManifestSchema": "krr-native-build-source-manifest-v1",
        "root": str(source_root), "head": selected.source_head, "files": absolute_rows,
        "trackedPaths": [row["path"] for row in absolute_rows], "untrackedPaths": [],
        "missingTrackedPaths": [], "stableEndpoints": True})
    return FreshReferenceInputs(source_root, source_before, snapshot, materialization)


def resume_fresh_reference_inputs(root: Path, bundle: gate.Bundle, receipt: gate.JsonObject,
                                  selected: reference.ActiveReference, *,
                                  git_query: gate.GitQuery | None) -> FreshReferenceInputs:
    from html_performance_source_materialization import verify_selected_source_proof

    artifacts = gate._object(receipt.get("buildArtifacts"), "resume build artifacts")
    artifact = _receipt_file_pin(artifacts.get("baseline"), "resume reference build")
    build = bundle.json(artifact)
    gate.require(build.get("referenceRole") == "fresh-history-source", "resume reference role differs")
    materialization = _receipt_file_pin(build.get("selectedSourceProofRef"), "resume selected source proof")
    before = _receipt_file_pin(build.get("sourceBeforeRef"), "resume reference source before")
    snapshot = _receipt_file_pin(build.get("sourceSnapshotRef"), "resume reference snapshot")
    controller = _receipt_file_pin(build.get("controllerSourceBeforeRef"), "resume controller source before")
    for pin in (artifact, materialization, before, snapshot, controller):
        bundle.file(pin)
    proof = bundle.json(materialization)
    source_root = Path(gate._text(proof.get("materializedRoot"), "resume historical source root"))
    controller_pin = {"path": controller["path"], "sha256": controller["sha256"]}
    verify_selected_source_proof(root, source_root, selected, controller_pin, proof, git_query=git_query)
    return FreshReferenceInputs(source_root, before, snapshot, materialization)
