from __future__ import annotations

from pathlib import Path

import html_performance_reference as reference
import verify_html_performance_evidence as gate
from html_production_capacity import load_capacity_binding
from html_production_encoding import write
from html_production_execution_inputs import _validate_planned_executable
from html_production_owner_lock import _fresh_owner_harness_lock
from html_production_parent import load_reference_parent
from html_production_pins import FilePin, _pinned_json
from html_production_process import _measurement_command
from html_production_resume_context import (
    _resume_catalog_validation_pin,
    _resume_context_pin,
)
from html_production_run_contract import (
    BatchSelection,
    ProductionRequest,
    ReferenceSelection,
    SourceSnapshot,
)


def select_reference(
    request: ProductionRequest, selection: BatchSelection, snapshot: SourceSnapshot,
) -> ReferenceSelection:
    _allow_catalog_diagnostic = request._allow_catalog_diagnostic
    capacity_document = request.capacity_document
    capacity_document_sha256 = request.capacity_document_sha256
    catalog_capture_validation = snapshot.catalog_capture_validation
    catalog_conditions = selection.catalog_conditions
    fixed_epoch = request.fixed_epoch
    git_query = selection.git_query
    initial = snapshot.initial
    lifecycle = selection.lifecycle
    output = request.output
    reference_parent_wrapper = request.reference_parent_wrapper
    reference_parent_wrapper_sha256 = request.reference_parent_wrapper_sha256
    require_source_stable = snapshot.require_source_stable
    resume_batch = request.resume_batch
    resumed_bundle = selection.resumed_bundle
    resumed_receipt = selection.resumed_receipt
    root = request.root
    reference_proof: reference.ReferenceParentProof | None = None
    reference_contract: gate.JsonObject | None = None
    reference_wrapper_pin: FilePin | None = None
    reference_transport_refs: list[FilePin] = []
    fresh_reference: reference.ActiveReference | None = None
    if reference_parent_wrapper is not None and reference_parent_wrapper_sha256 is not None:
        (reference_proof, reference_contract, reference_wrapper_pin,
         reference_transport_refs) = load_reference_parent(
            root, reference_parent_wrapper, reference_parent_wrapper_sha256,
            git_query=git_query,
        )
        _validate_planned_executable(
            _pinned_json(Path(reference_wrapper_pin["path"]), reference_wrapper_pin["sha256"]),
            {"path": str(reference_proof.frozen_binary_path), "sha256": reference_proof.binary_sha256},
            reference_proof=reference_proof,
        )
    elif catalog_conditions is not None and not _allow_catalog_diagnostic:
        def reference_query(path: Path, args: tuple[str, ...]) -> str:
            return gate.git(path, *args, git_query=git_query)
        selected = reference.active_reference_at_commit(
            root, gate._text(initial["head"], "source HEAD"), reference_query,
            allow_legacy_missing=True,
        )
        if selected is None:
            raise ValueError("active performance reference is required")
        fresh_reference = selected
        role = "fresh-history-source-" + selected.record_id
        reference_contract = {"role": role, "armId": role,
                              "referenceKind": "fresh-history-source", "recordId": selected.record_id,
                              "originalArm": "candidate", "publishedSdk": False,
                              "parentHead": selected.source_head}
    owner_lock = (_fresh_owner_harness_lock(root)
                  if fixed_epoch is None and (fresh_reference is not None or reference_proof is not None)
                  else None)
    _measurement_command(["just", "runtime-bundle-check"], cwd=root, role="preflight", log_directory=lifecycle)
    require_source_stable("source changed during runtime bundle check")
    if capacity_document is None or capacity_document_sha256 is None:
        raise ValueError("capacity binding input required before builds")
    binding = load_capacity_binding(root, capacity_document, capacity_document_sha256)
    output.mkdir(parents=True)
    catalog_capture_validation_pin: FilePin | None = None
    if catalog_capture_validation is not None:
        catalog_capture_validation_pin = write(
            output / "catalog-chrome-capture-validation.json", catalog_capture_validation,
        )
        if resumed_receipt is not None and resumed_bundle is not None:
            catalog_capture_validation_pin = _resume_context_pin(
                resumed_bundle, resumed_receipt, catalog_capture_validation_pin,
                _resume_catalog_validation_pin(
                    resumed_bundle, resumed_receipt,
                    resume_batch.resolve() / "catalog-chrome-capture-validation.json"
                    if resume_batch is not None else None,
                ),
            )
    harness = root / gate.HARNESS_ROOT
    lock = harness / "Cargo.lock"
    expected_current_lock = gate.LOCK_SHA if owner_lock is None else owner_lock[1]
    gate.require(gate.sha256(lock) == expected_current_lock, "common lock pin differs")
    return ReferenceSelection(
        reference_proof=reference_proof, reference_contract=reference_contract,
        reference_wrapper_pin=reference_wrapper_pin,
        reference_transport_refs=reference_transport_refs, fresh_reference=fresh_reference,
        owner_lock=owner_lock, binding=binding,
        catalog_capture_validation_pin=catalog_capture_validation_pin, harness=harness, lock=lock,
    )
