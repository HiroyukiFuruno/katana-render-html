from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_pins import FilePin, _pinned_file
from html_production_worker_files import write_exclusive

BATCH_RECEIPT_SCHEMA = "krr-html-performance-batch-receipt-v1"
BATCH_RECEIPT_SCHEMA_V2 = "krr-html-performance-batch-receipt-v2"
BATCH_RECEIPT_SCHEMA_V3 = "krr-html-performance-batch-receipt-v3"


def _receipt_file_pin(value: object, label: str) -> FilePin:
    pin = gate._object(value, label)
    path = Path(gate._text(pin.get("path"), label + " path"))
    checksum = gate._text(pin.get("sha256"), label + " SHA")
    _pinned_file(path, checksum)
    return {"path": str(path), "sha256": checksum}


def _attempt_condition_id(bundle: gate.Bundle, attempt: Mapping[str, object]) -> str:
    expected = bundle.json(attempt["expected"])
    catalog = gate._object(expected.get("catalogCondition"), "batch catalog condition")
    return gate._text(catalog.get("condition_id"), "batch condition id")


def write_batch_receipt(
    output: Path,
    *,
    head: str,
    source_before: FilePin,
    source_end: FilePin,
    context_before: FilePin,
    context_end: FilePin,
    build_artifacts: Mapping[str, FilePin],
    build_pins: Sequence[FilePin],
    condition_ids: Sequence[str],
    complete_condition_ids: Sequence[str],
    policy_accepted: bool,
    attempts: Sequence[Mapping[str, FilePin]],
    bundle: Path,
    catalog_validation: FilePin | None = None,
    epoch_context: FilePin | None = None,
    partial_condition: FilePin | None = None,
) -> FilePin:
    ordered_ids = list(condition_ids)
    complete_ids = list(complete_condition_ids)
    gate.require(len(ordered_ids) == len(set(ordered_ids)), "batch condition ids are duplicated")
    gate.require(set(complete_ids) <= set(ordered_ids),
                 "batch complete condition is outside the batch")
    batch_attempts = [dict(attempt) for attempt in attempts]
    receipt: gate.JsonObject = {
        "schema": BATCH_RECEIPT_SCHEMA_V2 if catalog_validation is not None else BATCH_RECEIPT_SCHEMA,
        "status": "closed",
        "formalAccepted": epoch_context is None and policy_accepted and len(complete_ids) == 84 and len(ordered_ids) == 84,
        "policyAccepted": policy_accepted,
        "head": head,
        "conditionIds": ordered_ids,
        "completeConditionIds": complete_ids,
        "source": {"before": source_before, "end": source_end},
        "contexts": {"before": context_before, "end": context_end},
        "buildArtifacts": dict(build_artifacts),
        "buildPins": list(build_pins),
        "attempts": batch_attempts,
        "bundle": {"path": str((bundle / "bundle.json").resolve()),
                    "sha256": gate.sha256(bundle / "bundle.json")},
    }
    if catalog_validation is not None:
        receipt["catalogCaptureValidationRef"] = catalog_validation
    if epoch_context is not None:
        receipt["epochContextRef"] = epoch_context
    if partial_condition is not None:
        gate.require(catalog_validation is not None, "partial condition requires catalog validation")
        receipt["schema"] = BATCH_RECEIPT_SCHEMA_V3
        receipt["partialConditionRef"] = partial_condition
    return write_exclusive(output / "batch-receipt.json", receipt)
