from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from html_verify_attempt_acceptance import assess_reports
from html_verify_attempt_inputs import validate_attempt_inputs
from html_verify_attempt_source import authenticate_attempt
from html_verify_bundle import Bundle
from html_verify_contracts import SharedCurrentSource
from html_verify_fields import GitQuery, JsonObject
from html_verify_worker_reports import collect_reports


def validate_attempt(bundle: Bundle, root: Path, attempt: JsonObject, *,
                     git_query: GitQuery | None = None,
                     validated_builds: Mapping[str, JsonObject] | None = None,
                     reuse_context: object = None,
                     remote_context: object = None,
                     shared_source: SharedCurrentSource | None = None,
                     memory_policy_version: str | None = None,
                     memory_assessment_sink: list[JsonObject] | None = None,
                     memory_exception_sink: list[JsonObject] | None = None,
                     memory_acceptance_sink: list[bool] | None = None,
                     allow_memory_rejected: bool = False,
                     fixed_reference_rows: JsonObject | None = None) -> JsonObject:
    record, source, validated_builds = authenticate_attempt(
        bundle, root, attempt, git_query, validated_builds, reuse_context, remote_context,
        shared_source, memory_policy_version,
    )
    inputs = validate_attempt_inputs(bundle, root, record, source, validated_builds, remote_context)
    reports = collect_reports(bundle, root, record, inputs, fixed_reference_rows, git_query)
    return assess_reports(
        bundle, root, record, source, inputs.plan, reports, memory_policy_version,
        memory_assessment_sink, memory_exception_sink, memory_acceptance_sink, allow_memory_rejected,
    )
