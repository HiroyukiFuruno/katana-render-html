from __future__ import annotations

from pathlib import Path
from typing import cast

import verify_html_performance_evidence as gate
from html_production_capacity import capacity_transport_refs
from html_production_evidence_contract import BatchResult, EndContext, TransportInputs
from html_production_pins import FilePin, SizedFilePin
from html_production_preparation_contract import PlannedBatch


def collect_references(
    batch: PlannedBatch, outcome: BatchResult, closing: EndContext,
) -> TransportInputs:
    after_context = closing.after_context
    all_measurement_rows = batch.catalog.all_measurement_rows
    approved = batch.setup.workspace.approved
    before_context = batch.opening.before_context
    before_pin = batch.opening.before_pin
    binaries = batch.artifacts.binaries
    binding = batch.setup.baseline.binding
    build_inputs = batch.setup.workspace.build_inputs
    build_pins = batch.artifacts.build_pins
    catalog_binary_refs = batch.setup.selection.catalog_binary_refs
    catalog_capture_validation_pin = batch.setup.baseline.catalog_capture_validation_pin
    catalog_manifest_path = batch.setup.request.catalog_manifest_path
    catalog_manifest_pin = batch.setup.selection.catalog_manifest_pin
    catalog_plan_pin = batch.setup.selection.catalog_plan_pin
    checkpoint_pins = outcome.completed.checkpoint_pins
    end_pin = closing.end_pin
    fixed_context_pin = batch.opening.fixed_context_pin
    fixed_epoch = batch.setup.request.fixed_epoch
    frozen_pin = batch.setup.selection.frozen_pin
    origin_bundle = batch.setup.snapshot.origin_bundle
    planned_transport_refs = batch.schedule.planned_transport_refs
    program_head = batch.opening.program_head
    program_records = batch.opening.program_records
    reference_transport_refs = batch.setup.baseline.reference_transport_refs
    resumed_bundle = batch.setup.selection.resumed_bundle
    retention_transport_pins = outcome.completed.retention_transport_pins
    root = batch.setup.request.root
    source_end = closing.source_end
    worker_attempt_pins = outcome.completed.worker_attempt_pins
    refs: list[FilePin] = [build_inputs.source_before, source_end, approved, build_inputs.snapshot,
                           before_pin, end_pin, build_inputs.capacity_input, *build_pins,
                           *planned_transport_refs,
                           *[FilePin(path=str(p), sha256=gate.sha256(p)) for p in binaries.values()],
                           *checkpoint_pins, *worker_attempt_pins, *retention_transport_pins,
                           *capacity_transport_refs(binding)]
    if fixed_context_pin is not None:
        refs.append(fixed_context_pin)
    if frozen_pin is not None:
        refs.append(frozen_pin)
    refs.extend(reference_transport_refs)
    checkout_sources: list[tuple[str, gate.SourceRecords]] = []
    if resumed_bundle is not None:
        refs.extend(
            FilePin(path=gate._text(item.get("originalPath"), "resumed bundle path"),
                    sha256=gate._text(item.get("sha256"), "resumed bundle SHA"))
            for item in gate._objects(resumed_bundle.manifest.get("files"), "resumed bundle files")
        )
    if origin_bundle is not None and fixed_epoch is not None:
        refs.append({"path": str(fixed_epoch["directory"] / "bundle.json"),
                     "sha256": fixed_epoch["manifest_sha256"]})
        refs.extend(
            FilePin(path=gate._text(item.get("originalPath"), "origin bundle path"),
                    sha256=gate._text(item.get("sha256"), "origin bundle SHA"))
            for item in gate._objects(origin_bundle.manifest.get("files"), "origin bundle files")
        )
        if program_head is None:
            raise ValueError("fixed epoch program HEAD is missing")
        checkout_sources = [(program_head, program_records)]
        for endpoint in (before_context, after_context):
            live = gate._object(endpoint.get("liveCheckout"), "live checkout")
            checkout_sources.append((gate._text(live.get("head"), "live program HEAD"),
                                     gate._v3_live_programs(root, live)))
    for row in all_measurement_rows:
        refs.append(FilePin(path=str(row["plan_path"]), sha256=gate.sha256(cast(Path, row["plan_path"]))))
        if row["dom"] is not None:
            refs.append(FilePin(path=str(row["dom"]), sha256=gate.sha256(cast(Path, row["dom"]))))
        if row["catalog"]:
            operation_evidence_pin = cast(FilePin, row["operation_evidence"])
            capture = cast(FilePin, row["capture"])
            refs.extend([operation_evidence_pin, capture,
                         cast(SizedFilePin, row["chrome_capture"]),
                         cast(SizedFilePin, row["chrome_receipt"]),
                         cast(SizedFilePin, row["font_identity_request"]),
                         cast(SizedFilePin, row["font_identity_response"]),
                         *cast(list[FilePin], row["link_captures"])])
    if catalog_manifest_path is not None and catalog_manifest_pin is not None:
        refs.append(catalog_manifest_pin)
    if catalog_plan_pin is not None:
        refs.append(catalog_plan_pin)
    if catalog_capture_validation_pin is not None:
        refs.append(catalog_capture_validation_pin)
    if catalog_binary_refs is not None:
        refs.extend((catalog_binary_refs.proof_ref,
                     catalog_binary_refs.build_report_ref,
                     catalog_binary_refs.binary_ref,
                     catalog_binary_refs.current_build_report_ref))
    return TransportInputs(
        refs=refs, checkout_sources=checkout_sources,
    )
