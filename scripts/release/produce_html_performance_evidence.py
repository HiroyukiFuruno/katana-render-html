#!/usr/bin/env python3
"""公開対象のclean sourceからbaseline/candidateを実行して3幅のpaired証跡を生成する。"""
from __future__ import annotations

from html_production_acceptance import _batch_formal_acceptance, _batch_policy_accepted
from html_production_arm_pins import expected_arm_pins, require_frozen_binary
from html_production_budget import _batch_deadline, _batch_mode, _require_batch_budget
from html_production_build import (
    cargo_build_artifacts,
    expected_build,
    guarded_arm_build,
)
from html_production_build_support import _bytes
from html_production_build_types import ArmBuildResult, ExpectedBuild
from html_production_candidate_proof import produce_candidate_build_proof
from html_production_capacity import (
    CapacityBinding,
    capacity_transport_refs,
    load_capacity_binding,
)
from html_production_catalog import load_catalog_conditions
from html_production_catalog_capture import (
    _catalog_operation_stream,
    validate_interaction,
)
from html_production_catalog_types import CatalogCondition, Viewport
from html_production_checkpoint import write_condition_checkpoint
from html_production_cli import main
from html_production_closed_attempts import (
    _reassessment_candidates,
    _validate_live_epoch_inputs,
)
from html_production_closed_batch import load_closed_batch
from html_production_commands import command
from html_production_completion import (
    _completed_batch_ids,
    _measured_phase_record_count,
    _saved_phase_record_count,
)
from html_production_condition_inputs import (
    _condition_pin_file,
    _condition_provenance,
    _preflight_condition_transport_refs,
)
from html_production_context import context
from html_production_contracts import ExpectedPerformance
from html_production_encoding import encoded, write
from html_production_execution_inputs import _validate_planned_executable
from html_production_failed_receipt import (
    _finalize_with_failure_receipt,
    _seal_failed_batch,
)
from html_production_git import _make_git_query
from html_production_interruption import BatchBudgetExhausted, WorkerHostLoadExhausted
from html_production_inventory import _live_checkout, file_state
from html_production_limits import BATCH_WORK_BUDGET_SECONDS, MAX_WORKER_LOAD
from html_production_locks import candidate_build_locks
from html_production_measurement_policy import (
    _condition_measurement_policy,
    _condition_result,
    _known_fragment_failure_sequence,
)
from html_production_operation_manifest import _catalog_pair_manifest_fields
from html_production_orchestration import produce
from html_production_owner_lock import _fresh_owner_harness_lock
from html_production_pairs import _collect_condition_worker_pairs
from html_production_parent import load_reference_parent
from html_production_pins import FilePin, _pinned_file, _pinned_json
from html_production_preflight import (
    _planned_transport_refs,
    _preflight_planned_transport,
    _validate_planned_inputs,
)
from html_production_process import _measurement_command, observe_native_cli_command
from html_production_process_contract import (
    MEASUREMENT_LIMITS,
    MeasurementRole,
    _environment_sha256,
)
from html_production_provenance_types import (
    ArmPin,
    ContextSnapshot,
    EpochContextSnapshot,
    FixedEpochContextInput,
    ToolContext,
)
from html_production_quiet_window import await_quiet
from html_production_receipts import (
    BATCH_RECEIPT_SCHEMA,
    BATCH_RECEIPT_SCHEMA_V2,
    _attempt_condition_id,
    _receipt_file_pin,
    write_batch_receipt,
)
from html_production_report import _build_worker_report
from html_production_resume_builds import _resume_builds, _validate_empty_resume_builds
from html_production_resume_context import (
    _resume_candidate_snapshot_pin,
    _resume_catalog_validation_pin,
    _resume_condition_plan,
    _resume_context_pin,
    _resume_fixed_source_pins,
    _resume_legacy_source_before,
)
from html_production_resume_load import _require_cpu_busy_resume
from html_production_resume_pairs import _resume_partial_worker_pairs
from html_production_resume_validation import (
    _validate_resume_batch,
    _validate_resume_worker_roles,
)
from html_production_sample import collect_worker_sample
from html_production_selection import _catalog_ordered_attempts, _select_batch_rows
from html_production_source import source, write_build_source_inputs
from html_production_transport_files import (
    _clone_transport_file,
    write_transport_bundle,
)
from html_production_transport_programs import (
    _program_storage_path,
    _program_transport_blobs,
    _program_transport_sources,
)
from html_production_verification import (
    _verify_and_seal_catalog_batch,
    write_formal_verification_receipt,
)
from html_production_worker_environment import (
    WORKER_METADATA_KEYS,
    _performance_worker_environment,
    _worker_environment_projection,
    _worker_runtime_identity,
)
from html_production_worker_failure import _worker_failure_can_continue
from html_production_worker_files import (
    _append_worker_attempt_pins,
    worker_attempts_directory,
    worker_sample,
    write_exclusive,
)
from html_production_worker_observation import observe_worker_attempt
from html_production_worker_types import ConditionWorkerCollection, IncompleteWorkerPair

__all__ = (
    "ArmBuildResult", "ArmPin", "BATCH_RECEIPT_SCHEMA", "BATCH_RECEIPT_SCHEMA_V2",
    "BATCH_WORK_BUDGET_SECONDS", "BatchBudgetExhausted", "CapacityBinding", "CatalogCondition",
    "ConditionWorkerCollection", "ContextSnapshot", "EpochContextSnapshot", "ExpectedBuild",
    "ExpectedPerformance", "FilePin", "FixedEpochContextInput", "IncompleteWorkerPair",
    "MAX_WORKER_LOAD", "MEASUREMENT_LIMITS", "MeasurementRole", "ToolContext", "Viewport",
    "WORKER_METADATA_KEYS", "WorkerHostLoadExhausted", "_append_worker_attempt_pins",
    "_attempt_condition_id", "_batch_deadline", "_batch_formal_acceptance", "_batch_mode",
    "_batch_policy_accepted", "_build_worker_report", "_bytes", "_catalog_operation_stream",
    "_catalog_ordered_attempts", "_catalog_pair_manifest_fields", "_clone_transport_file",
    "_collect_condition_worker_pairs", "_completed_batch_ids", "_condition_measurement_policy",
    "_condition_pin_file", "_condition_provenance", "_condition_result", "_environment_sha256",
    "_finalize_with_failure_receipt", "_fresh_owner_harness_lock", "_known_fragment_failure_sequence",
    "_live_checkout", "_make_git_query", "_measured_phase_record_count", "_measurement_command",
    "_performance_worker_environment", "_pinned_file", "_pinned_json", "_planned_transport_refs",
    "_preflight_condition_transport_refs", "_preflight_planned_transport", "_program_storage_path",
    "_program_transport_blobs", "_program_transport_sources", "_reassessment_candidates",
    "_receipt_file_pin", "_require_batch_budget", "_require_cpu_busy_resume", "_resume_builds",
    "_resume_candidate_snapshot_pin", "_resume_catalog_validation_pin", "_resume_condition_plan",
    "_resume_context_pin", "_resume_fixed_source_pins", "_resume_legacy_source_before",
    "_resume_partial_worker_pairs", "_saved_phase_record_count", "_seal_failed_batch",
    "_select_batch_rows", "_validate_empty_resume_builds", "_validate_live_epoch_inputs",
    "_validate_planned_executable", "_validate_planned_inputs", "_validate_resume_batch",
    "_validate_resume_worker_roles", "_verify_and_seal_catalog_batch",
    "_worker_environment_projection", "_worker_failure_can_continue", "_worker_runtime_identity",
    "await_quiet", "candidate_build_locks", "capacity_transport_refs", "cargo_build_artifacts",
    "collect_worker_sample", "command", "context", "encoded", "expected_arm_pins", "expected_build",
    "file_state", "guarded_arm_build", "load_capacity_binding", "load_catalog_conditions",
    "load_closed_batch", "load_reference_parent", "main", "observe_native_cli_command",
    "observe_worker_attempt", "produce", "produce_candidate_build_proof", "require_frozen_binary",
    "source", "validate_interaction", "worker_attempts_directory", "worker_sample", "write",
    "write_batch_receipt", "write_build_source_inputs", "write_condition_checkpoint",
    "write_exclusive", "write_formal_verification_receipt", "write_transport_bundle",
)


if __name__ == "__main__":
    raise SystemExit(main())
