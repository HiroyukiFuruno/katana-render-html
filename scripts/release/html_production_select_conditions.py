from __future__ import annotations

import os
import platform
import time

import html_performance_host_load_validation as load_validation
import html_performance_memory_policy as memory_policy
import verify_html_performance_evidence as gate
from html_production_budget import _batch_deadline, _batch_mode
from html_production_catalog import load_catalog_conditions
from html_production_catalog_types import CatalogCondition
from html_production_closed_batch import load_closed_batch
from html_production_commands import command
from html_production_git import _make_git_query
from html_production_pins import FilePin
from html_production_receipts import _attempt_condition_id, _receipt_file_pin
from html_production_resume_load import _require_cpu_busy_resume
from html_production_run_contract import BatchSelection, ProductionRequest
from html_production_selection import (
    _checked_requested_ids,
    _row_condition_id,
    _select_batch_rows,
)


def select_conditions(
    request: ProductionRequest,
) -> BatchSelection:
    _allow_catalog_diagnostic = request._allow_catalog_diagnostic
    _allow_legacy_diagnostic = request._allow_legacy_diagnostic
    catalog_manifest_path = request.catalog_manifest_path
    condition_ids = request.condition_ids
    fixed_epoch = request.fixed_epoch
    fixed_reference = request.fixed_reference
    max_conditions = request.max_conditions
    output = request.output
    reference_parent_wrapper = request.reference_parent_wrapper
    reference_parent_wrapper_sha256 = request.reference_parent_wrapper_sha256
    resume_batch = request.resume_batch
    root = request.root
    if catalog_manifest_path is None and not _allow_legacy_diagnostic:
        raise ValueError("catalog capture manifest required for formal performance production")
    gate.require(condition_ids is None or catalog_manifest_path is not None,
                 "condition ids require a catalog")
    gate.require(not fixed_reference or (catalog_manifest_path is not None and fixed_epoch is None
                 and not _allow_catalog_diagnostic and not _allow_legacy_diagnostic),
                 "fixed reference requires the formal candidate catalog")
    _checked_requested_ids(condition_ids, max_conditions)
    gate.require(platform.system() == "Darwin" and platform.machine() == "arm64", "measurement lane requires macOS Apple Silicon")
    gate.require(not output.exists() and output.is_relative_to(root / "tmp"), "fresh ignored owned output required")
    load_validation.require_html_owner_cpu_observer_sources(root)
    if max_conditions is not None:
        gate.require(catalog_manifest_path is not None and 0 < max_conditions <= 84,
                     "batch max conditions requires a catalog and is between 1 and 84")
    gate.require(resume_batch is None or catalog_manifest_path is not None,
                 "batch resume requires a catalog")
    gate.require(fixed_epoch is None or resume_batch is not None
                 or reference_parent_wrapper is not None,
                 "new fixed epoch requires a verified baseline wrapper")
    gate.require((reference_parent_wrapper is None) == (reference_parent_wrapper_sha256 is None),
                 "reference parent wrapper requires its SHA256")
    gate.require(reference_parent_wrapper is None or catalog_manifest_path is not None,
                 "reference parent wrapper requires a catalog")
    batch_mode = _batch_mode(catalog_manifest_path, max_conditions, resume_batch)
    resumed_receipt: gate.JsonObject | None = None
    resumed_bundle: gate.Bundle | None = None
    resumed_attempts: list[dict[str, FilePin]] = []
    resumed_accepted_ids: list[str] = []
    lifecycle = output.parent / f"{output.name}.lifecycle"
    gate.require(not lifecycle.exists(), "fresh measurement lifecycle output required")
    git_query = _make_git_query(lifecycle, scratch_root=root / "tmp")
    frozen_rows: gate.JsonObject | None = None
    frozen_pin: FilePin | None = None
    reference_head: str | None = None
    reference_environment: gate.JsonObject | None = None
    if fixed_reference:
        from html_performance_frozen_projection import (
            REFERENCE_PATH,
            REFERENCE_SHA256,
            load_committed_reference,
        )

        reference_file = root / REFERENCE_PATH
        reference_head = gate.git(root, "rev-parse", "HEAD", git_query=git_query).strip()
        reference_environment = {
            "platform": platform.platform(),
            "cpuCount": os.cpu_count(),
            "rustc": command(["rustc", "-vV"], text=True, role="tool-query", log_directory=lifecycle),
            "cargo": command(["cargo", "-vV"], text=True, role="tool-query", log_directory=lifecycle),
        }
        frozen_rows = load_committed_reference(root, reference_head, transported=reference_file,
                                             measurement_environment=reference_environment, git_query=git_query)
        frozen_pin = {"path": str(reference_file), "sha256": REFERENCE_SHA256}
    if resume_batch is not None:
        resumed_receipt, resumed_bundle, resumed_attempts = load_closed_batch(
            resume_batch.resolve(), root, fixed_epoch=fixed_epoch, git_query=git_query,
            memory_policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION,
            accepted_condition_ids_sink=resumed_accepted_ids,
        )
        _require_cpu_busy_resume(resumed_bundle, resumed_attempts)
    # 既存結果の認証に新規採取の予算を消費しない。
    batch_started = time.monotonic()
    catalog_conditions: list[CatalogCondition] | None = None
    catalog_manifest_pin: FilePin | None = None
    catalog_plan_pin: FilePin | None = None
    catalog_binary_refs: gate.CatalogBinaryRefs | None = None
    if catalog_manifest_path is not None:
        (catalog_conditions, catalog_manifest_pin, catalog_plan_pin,
         catalog_binary_refs) = load_catalog_conditions(root, catalog_manifest_path)
    resumed_ids: list[str] = []
    if resumed_receipt is not None and resumed_bundle is not None:
        resumed_ids = [_attempt_condition_id(resumed_bundle, attempt) for attempt in resumed_attempts]
        gate.require(len(resumed_ids) == len(set(resumed_ids)), "resumed condition ids are duplicated")
    resumed_id_set = set(resumed_ids)
    prior_partial_pin: FilePin | None = None
    prior_partial: gate.JsonObject | None = None
    partial_condition_id: str | None = None
    if resumed_receipt is not None and "partialConditionRef" in resumed_receipt:
        gate.require(fixed_reference and fixed_epoch is None,
                     "partial condition requires original fixed-reference context")
        if resumed_bundle is None:
            raise ValueError("partial condition bundle is missing")
        prior_partial_pin = _receipt_file_pin(resumed_receipt["partialConditionRef"], "partial condition")
        prior_partial = resumed_bundle.json(prior_partial_pin)
        partial_condition_id = gate._text(prior_partial.get("conditionId"), "partial condition id")
    catalog_rows: list[gate.JsonObject] = [
        {"condition_id": condition["condition_id"]} for condition in catalog_conditions or []
    ]
    selected_ids = [_row_condition_id(row) for row in _select_batch_rows(
        catalog_rows, resumed_id_set, max_conditions, condition_ids, partial_condition_id=partial_condition_id,
    )]
    batch_deadline = _batch_deadline(batch_started, batch_mode, len(selected_ids))
    os.environ["GIT_OPTIONAL_LOCKS"] = "0"
    return BatchSelection(
        batch_mode=batch_mode, resumed_receipt=resumed_receipt, resumed_bundle=resumed_bundle,
        resumed_attempts=resumed_attempts, resumed_accepted_ids=resumed_accepted_ids,
        lifecycle=lifecycle, git_query=git_query, frozen_rows=frozen_rows, frozen_pin=frozen_pin,
        reference_head=reference_head, reference_environment=reference_environment,
        catalog_conditions=catalog_conditions, catalog_manifest_pin=catalog_manifest_pin,
        catalog_plan_pin=catalog_plan_pin, catalog_binary_refs=catalog_binary_refs,
        resumed_ids=resumed_ids, resumed_id_set=resumed_id_set, prior_partial_pin=prior_partial_pin,
        prior_partial=prior_partial, partial_condition_id=partial_condition_id,
        selected_ids=selected_ids, batch_deadline=batch_deadline,
    )
