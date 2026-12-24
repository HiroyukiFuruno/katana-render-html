from __future__ import annotations

import platform
from pathlib import Path
from typing import cast

import verify_html_performance_evidence as gate
from html_production_assessment import record_condition
from html_production_budget import (
    _require_batch_budget,
    condition_deadline,
    full_local_catalog,
)
from html_production_completed import CompletedConditions
from html_production_contracts import ExpectedPerformance
from html_production_evidence_contract import BatchResult
from html_production_interruption import (
    BatchBudgetExhausted,
    InterruptionPolicy,
    WorkerHostLoadExhausted,
)
from html_production_operation_manifest import _catalog_pair_manifest_fields
from html_production_pairs import _collect_condition_worker_pairs
from html_production_pins import FilePin
from html_production_preparation_contract import PlannedBatch
from html_production_receipts import _receipt_file_pin
from html_production_resume_pairs import _resume_partial_worker_pairs
from html_production_selection import _row_condition_id
from html_production_worker_files import _worker_attempt_pins_in, write_exclusive
from html_production_worker_types import CompletedWorkerPair, IncompleteWorkerPair


def collect_conditions(
    batch: PlannedBatch,
) -> BatchResult:
    arms = batch.inputs.arms
    selection = batch.setup.selection
    full_local = full_local_catalog(batch.setup.request, selection)
    batch_mode = batch.setup.selection.batch_mode
    binaries = batch.artifacts.binaries
    build_inputs = batch.setup.workspace.build_inputs
    builds = batch.artifacts.builds
    environment_sha = batch.opening.environment_sha
    fixed_epoch = batch.setup.request.fixed_epoch
    fixed_reference = batch.setup.request.fixed_reference
    lifecycle = batch.setup.selection.lifecycle
    lock = batch.setup.baseline.lock
    measurement_rows = batch.catalog.measurement_rows
    output = batch.setup.request.output
    planned = batch.schedule.planned
    resumed_bundle = batch.setup.selection.resumed_bundle
    resumed_receipt = batch.setup.selection.resumed_receipt
    root = batch.setup.request.root
    prior_partial = batch.setup.selection.prior_partial
    prior_partial_pin = batch.setup.selection.prior_partial_pin
    batch_failure: BaseException | None = None
    completed = CompletedConditions()
    host_load_skipped_ids: set[str] = set()
    interrupted_condition: tuple[Path, ExpectedPerformance, gate.JsonObject, FilePin, FilePin | None] | None = None
    if prior_partial is not None:
        gate.require(bool(measurement_rows) and prior_partial["conditionId"] ==
                     _row_condition_id(measurement_rows[0]), "resume the interrupted condition first")
    policy = InterruptionPolicy(batch_mode, fixed_reference, fixed_epoch is not None)
    for row in measurement_rows:
        # 中断前の試行を使った先頭の1条件には、今回の25試行分の時間を与えない。
        fresh = max(0, len(completed.checkpoint_pins) - int(selection.prior_partial is not None))
        batch_deadline = condition_deadline(selection.batch_deadline, completed=fresh, full_local=full_local)
        try:
            _require_batch_budget(batch_deadline)
        except BatchBudgetExhausted as error:
            batch_failure = error
            break
        fixture = cast(Path, row["fixture"])
        plan_path = cast(Path, row["plan_path"])
        plan_data = gate._object(row["plan"], "operation plan")
        row_viewport = gate._object(row["viewport"], "measurement viewport")
        width = gate._integer(row_viewport.get("width"), "viewport width")
        height = gate._integer(row_viewport.get("height"), "viewport height")
        folder = output / gate._text(row["folder_name"], "measurement folder")
        folder.mkdir()
        expected = planned[gate._text(row["folder_name"], "measurement folder")]
        viewport_value = expected["viewport"]
        completed_pairs: list[CompletedWorkerPair] = []
        incomplete_pairs: list[gate.JsonObject] = []
        resumed_pairs: dict[int, CompletedWorkerPair] | None = None
        resumed_incomplete: IncompleteWorkerPair | None = None
        if prior_partial is not None:
            if resumed_bundle is None or resumed_receipt is None:
                raise ValueError("partial condition resume inputs are missing")
            resumed_pairs, resumed_incomplete = _resume_partial_worker_pairs(
                resumed_bundle, resumed_receipt, prior_partial, expected, build_inputs.snapshot,
            )
        try:
            collection = _collect_condition_worker_pairs(
                folder=folder, row=row, expected=expected, fixture=fixture,
                plan_path=plan_path, width=width, height=height, viewport=viewport_value,
                builds=builds, binaries=binaries, arms=arms, root=root, lifecycle=lifecycle,
                lock=lock, snapshot=build_inputs.snapshot, environment_sha=environment_sha,
                batch_deadline=batch_deadline, overlap_observations=full_local,
                capture_runtime_execution=fixed_epoch is not None,
                frozen_reference_candidate=fixed_reference,
                resumed_pairs=resumed_pairs,
                resumed_incomplete=resumed_incomplete,
                on_completed_pair=completed_pairs.append
                if policy.saves_progress else None,
                on_incomplete_pair=incomplete_pairs.append
                if policy.saves_progress else None,
            )
        except (BatchBudgetExhausted, WorkerHostLoadExhausted) as error:
            if isinstance(error, WorkerHostLoadExhausted) and not batch_mode:
                raise
            observed_attempt_pins = _worker_attempt_pins_in(folder)
            completed.worker_attempt_pins.extend(observed_attempt_pins)
            if (not incomplete_pairs and resumed_incomplete is not None
                    and len(completed_pairs) == resumed_incomplete.order["pair_index"]):
                incomplete_pairs.append({"order": resumed_incomplete.order, "report": resumed_incomplete.report})
            if completed_pairs or incomplete_pairs:
                expected["reportPins"].extend(pair.report for pair in completed_pairs)
                partial_order: gate.JsonObject = {
                    "measurement_executed": True,
                    "input_sha256": expected["fixture_sha256"],
                    "environment_sha256": environment_sha,
                    "platform": platform.platform(),
                    "order": [pair.order for pair in completed_pairs],
                    "measurement_status": "fixedReference",
                }
                partial_order.update(_catalog_pair_manifest_fields(
                    plan_data, row["condition_id"], row["operation_evidence"]))
                incomplete_report: FilePin | None = None
                if incomplete_pairs:
                    (checkpoint,) = incomplete_pairs
                    partial_order["incompletePair"] = checkpoint
                    incomplete_report = _receipt_file_pin(checkpoint["report"], "incomplete worker report")
                pair_manifest = write_exclusive(folder / "reports/partial-pair-manifest.json", partial_order)
                interrupted_condition = (folder, expected, row, pair_manifest, incomplete_report)
            batch_failure = error
            if policy.can_defer(
                error, resuming=prior_partial is not None,
                checkpoint_saved=interrupted_condition is not None,
                attempts_recorded=bool(observed_attempt_pins),
            ):
                host_load_skipped_ids.add(_row_condition_id(row))
                continue
            break
        except BaseException as error:
            if not batch_mode:
                raise
            completed.worker_attempt_pins.extend(_worker_attempt_pins_in(folder))
            batch_failure = error
            break
        prior_partial_pin = None
        prior_partial = None
        retention_error = record_condition(
            row=row, collection=collection, expected=expected, folder=folder,
            batch=batch, completed=completed, batch_deadline=batch_deadline,
        )
        if retention_error is not None:
            batch_failure = retention_error
            break
    return BatchResult(
        batch_failure=batch_failure, completed=completed,
        host_load_skipped_ids=host_load_skipped_ids, interrupted_condition=interrupted_condition,
        prior_partial_pin=prior_partial_pin,
    )
