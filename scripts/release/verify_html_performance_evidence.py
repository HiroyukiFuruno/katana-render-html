#!/usr/bin/env python3
"""実測paired evidenceを再集計し、公開前の時間・RSS非劣化を検証する。"""
from __future__ import annotations

from html_verify_acceptance import (
    _require_catalog_attempt_set,
    _require_formal_release_result,
    _require_html84_acceptance,
)
from html_verify_acquire import acquire
from html_verify_acquisition import (
    OWNER_BASE_BRANCH,
    OWNER_WORKFLOW_PATH,
    _verify_catalog_diagnostic,
    _verify_legacy_diagnostic,
)
from html_verify_aggregate import (
    _aggregate_grouped_reports,
    _group_reports,
    aggregate_reports,
)
from html_verify_attempt import validate_attempt
from html_verify_baseline import baseline_arm_id, non_comparable_baseline_fragment
from html_verify_build_artifact import _recorded_capacity_state, cargo_build_artifacts
from html_verify_build_environment import (
    _canonical_build_path,
    selected_historical_lock,
)
from html_verify_build_plan import (
    RUNTIME_MANIFESTS,
    _runtime_lock_packages,
    expected_build,
)
from html_verify_build_proof import _validate_build_proof
from html_verify_builds import validate_expected_builds
from html_verify_bundle import Bundle
from html_verify_candidate import validate_candidate_build_proof
from html_verify_capacity import guarded_build_argv, validate_guarded_build_argv
from html_verify_catalog_binary import (
    validate_catalog_binary_closure,
    validate_catalog_binary_proof,
)
from html_verify_catalog_input import catalog_operation_stream
from html_verify_cli import main
from html_verify_cli_policy import (
    _require_cli_current_memory,
    _verify_reuse_request_with_policy,
)
from html_verify_committed import (
    _committed_blob_records,
    _historical_reference_source,
    committed_records,
)
from html_verify_contract import source_contract
from html_verify_contract_constants import (
    DEFAULT_BASELINE_ARM_ID,
    ENDPOINT_FLAGS,
    HARNESS_ROOT,
    LOCK_SHA,
    NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES,
    SOURCE_KEYS,
    VIEWPORTS,
    PendingEvidence,
)
from html_verify_contracts import (
    ExpectedBuild,
    RustTool,
    SharedCurrentSource,
    SourceEpochV3Validation,
    _memory_policy_kwargs,
)
from html_verify_current import (
    _source_for_validation,
    _verified_reuse_context,
    current_source,
)
from html_verify_endpoints import _v3_json_digest, _v3_origin_and_endpoints
from html_verify_epoch import PartialEpochCurrentBuild, _verified_partial_epoch_source
from html_verify_execution_inputs import (
    authenticated_measurement_input_refs,
    execution_binary_refs,
    planned_execution_inputs,
    require_execution_binary_role,
)
from html_verify_fields import FileReader, GitQuery, JsonObject, SourceRecords
from html_verify_file_identity import CatalogBinaryRefs, FilePin
from html_verify_fixture import _fixture_expected_state, _same_json
from html_verify_git import (
    _git_output,
    git,
    read_json,
    records_map,
    require_no_git_replacements,
    unique_object,
)
from html_verify_guard import digest, require, sha256
from html_verify_historical_build import HistoricalBuildReader
from html_verify_json_fields import _array, _object, _objects, _text
from html_verify_live import _v3_live_programs, fixed_source_pair
from html_verify_memory import _require_v2_memory_policy
from html_verify_noncomparable import _validate_noncomparable_baseline_order
from html_verify_numbers import _integer, _numeric
from html_verify_policy import (
    DISPLAY_COMPLETION_PHASES,
    PHASES,
    _finite_number,
    _is_proven_zero_scroll_full_y,
    _nonnegative_number,
    _number,
    _percentile,
)
from html_verify_policy_gate import evaluate_measurement_policy
from html_verify_program_auth import _v3_authenticate_programs
from html_verify_program_cache import _v3_program_source
from html_verify_provenance import (
    _required_context_input_refs,
    provenance_file_refs,
    validate_context_input_refs,
)
from html_verify_release import _verify, verify, verify_source_reuse
from html_verify_report import _phase_sample, _validate_report
from html_verify_reuse import _verified_v3_reuse_context
from html_verify_runtime_identity import (
    validate_v3_worker_runtime_execution,
    validate_worker_runtime_environment,
)
from html_verify_rust_tools import (
    resolve_rust_tool,
    rust_tool_launcher_pin,
    validate_rust_tool_pin,
)
from html_verify_sample import validate_measurement_sample
from html_verify_worker import _validate_worker_lifecycle_identity

__all__ = (
    "Bundle", "CatalogBinaryRefs", "DEFAULT_BASELINE_ARM_ID", "DISPLAY_COMPLETION_PHASES",
    "ENDPOINT_FLAGS", "ExpectedBuild", "FilePin", "FileReader", "GitQuery", "HARNESS_ROOT",
    "HistoricalBuildReader", "JsonObject", "LOCK_SHA", "NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES",
    "OWNER_BASE_BRANCH", "OWNER_WORKFLOW_PATH", "PHASES", "PartialEpochCurrentBuild",
    "PendingEvidence", "RUNTIME_MANIFESTS", "RustTool", "SOURCE_KEYS", "SharedCurrentSource",
    "SourceEpochV3Validation", "SourceRecords", "VIEWPORTS", "_aggregate_grouped_reports", "_array",
    "_canonical_build_path", "_committed_blob_records", "_finite_number", "_fixture_expected_state",
    "_git_output", "_group_reports", "_historical_reference_source", "_integer",
    "_is_proven_zero_scroll_full_y", "_memory_policy_kwargs", "_nonnegative_number", "_number",
    "_numeric", "_object", "_objects", "_percentile", "_phase_sample", "_recorded_capacity_state",
    "_require_catalog_attempt_set", "_require_cli_current_memory", "_require_formal_release_result",
    "_require_html84_acceptance", "_require_v2_memory_policy", "_required_context_input_refs",
    "_runtime_lock_packages", "_same_json", "_source_for_validation", "_text",
    "_v3_authenticate_programs", "_v3_json_digest", "_v3_live_programs", "_v3_origin_and_endpoints",
    "_v3_program_source", "_validate_build_proof", "_validate_noncomparable_baseline_order",
    "_validate_report", "_validate_worker_lifecycle_identity", "_verified_partial_epoch_source",
    "_verified_reuse_context", "_verified_v3_reuse_context", "_verify", "_verify_catalog_diagnostic",
    "_verify_legacy_diagnostic", "_verify_reuse_request_with_policy", "acquire", "aggregate_reports",
    "authenticated_measurement_input_refs", "baseline_arm_id", "cargo_build_artifacts",
    "catalog_operation_stream", "committed_records", "current_source", "digest",
    "evaluate_measurement_policy", "execution_binary_refs", "expected_build", "fixed_source_pair",
    "git", "guarded_build_argv", "main", "non_comparable_baseline_fragment",
    "planned_execution_inputs", "provenance_file_refs", "read_json", "records_map", "require",
    "require_execution_binary_role", "require_no_git_replacements", "resolve_rust_tool",
    "rust_tool_launcher_pin", "selected_historical_lock", "sha256", "source_contract", "unique_object",
    "validate_attempt", "validate_candidate_build_proof", "validate_catalog_binary_closure",
    "validate_catalog_binary_proof", "validate_context_input_refs", "validate_expected_builds",
    "validate_guarded_build_argv", "validate_measurement_sample", "validate_rust_tool_pin",
    "validate_v3_worker_runtime_execution", "validate_worker_runtime_environment", "verify",
    "verify_source_reuse",
)


if __name__ == "__main__":
    raise SystemExit(main())
