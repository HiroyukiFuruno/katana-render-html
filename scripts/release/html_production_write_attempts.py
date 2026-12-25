from __future__ import annotations

import verify_html_performance_evidence as gate
from html_production_encoding import write
from html_production_evidence_contract import (
    AttemptManifest,
    BatchResult,
    EndContext,
    TransportInputs,
)
from html_production_pins import FilePin
from html_production_preparation_contract import PlannedBatch
from html_production_selection import _catalog_ordered_attempts, _row_condition_id
from html_production_worker_files import write_exclusive


def write_attempts(
    batch: PlannedBatch, outcome: BatchResult, closing: EndContext, payload: TransportInputs,
) -> AttemptManifest:
    all_condition_ids = batch.catalog.all_condition_ids
    approved = batch.setup.workspace.approved
    before_pin = batch.opening.before_pin
    build_inputs = batch.setup.workspace.build_inputs
    catalog_conditions = batch.setup.selection.catalog_conditions
    completed_rows = outcome.completed.completed_rows
    end_pin = closing.end_pin
    expected_all = outcome.completed.expected_all
    fixed_context_pin = batch.opening.fixed_context_pin
    fixed_epoch = batch.setup.request.fixed_epoch
    fixed_pair = closing.fixed_pair
    flags = closing.flags
    interrupted_condition = outcome.interrupted_condition
    inventory_digest = batch.setup.workspace.inventory_digest
    lifecycle = batch.setup.selection.lifecycle
    output = batch.setup.request.output
    prior_partial_pin = outcome.prior_partial_pin
    refs = payload.refs
    resumed_attempts = batch.setup.selection.resumed_attempts
    resumed_ids = batch.setup.selection.resumed_ids
    source_end = closing.source_end
    transport_attempts: list[dict[str, FilePin]] = list(resumed_attempts)
    partial_condition_pin = prior_partial_pin
    if interrupted_condition is not None and all(flags.values()) and fixed_epoch is None:
        partial_folder, partial_expected, partial_row, partial_manifest, incomplete_report = interrupted_condition
        partial_expected["sourcePair"] = {
            "before": build_inputs.source_before, "end": source_end,
            "approvedSourceRef": approved, "inputPins": [approved, build_inputs.capacity_input],
            "approvedInventoryDigest": inventory_digest, "snapshot": build_inputs.snapshot,
        }
        partial_expected["endpointRefs"] = {"before": before_pin, "end": end_pin}
        partial_expected_pin = write_exclusive(partial_folder / "partial-expected.json", partial_expected)
        partial_condition_pin = write_exclusive(partial_folder / "partial-condition.json", {
            "schema": "krr-html-performance-partial-condition-v1",
            "conditionId": _row_condition_id(partial_row),
            "expected": partial_expected_pin, "pairManifest": partial_manifest,
        })
        refs.extend([partial_condition_pin, partial_expected_pin, partial_manifest, *partial_expected["reportPins"]])
        if incomplete_report is not None:
            refs.append(incomplete_report)
    for folder, expected, result, manifest_pin in expected_all:
        if fixed_epoch is None:
            expected["sourcePair"] = {"before": build_inputs.source_before, "end": source_end,
                "approvedSourceRef": approved, "inputPins": [approved, build_inputs.capacity_input],
                "approvedInventoryDigest": inventory_digest, "snapshot": build_inputs.snapshot}
        else:
            if fixed_pair is None or fixed_context_pin is None:
                raise ValueError("fixed epoch source contract is missing")
            expected["sourcePair"] = {"schema": "krr-html-performance-source-epoch-v3",
                "epochSourcePair": fixed_pair, "epochContextRef": fixed_context_pin,
                "beforeContextRef": before_pin, "endContextRef": end_pin}
        expected["endpointRefs"] = {"before": before_pin, "end": end_pin}
        result.update(flags)
        expected_pin = write(folder / "expected-enriched.json", expected)
        result_pin = write(folder / "result.json", result)
        transport_attempts.append({"expected": expected_pin, "result": result_pin, "pairManifest": manifest_pin})
        refs.extend([expected_pin, result_pin, manifest_pin, *expected["reportPins"]])
    if catalog_conditions is not None:
        # 個別実行の順序と目録順は異なるため、証跡の目録だけを正規順へ戻す。
        transport_attempts = _catalog_ordered_attempts(
            all_condition_ids, [*resumed_ids, *map(_row_condition_id, completed_rows)], transport_attempts,
        )
    # 終了後に確定したrawとclosure記録も同じ輸送SHAへ束縛する。
    for log_directory in [lifecycle, *(output / "builds").glob("*.lifecycle")]:
        for path in sorted(log_directory.rglob("*")):
            if path.is_file():
                refs.append(FilePin(path=str(path), sha256=gate.sha256(path)))
    return AttemptManifest(
        partial_condition_pin=partial_condition_pin, transport_attempts=transport_attempts,
    )
