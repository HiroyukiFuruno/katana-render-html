from __future__ import annotations

from pathlib import Path

from html_verify_bundle import Bundle
from html_verify_endpoints import _v3_json_digest
from html_verify_fields import JsonObject
from html_verify_guard import digest, require, sha256
from html_verify_json_fields import _object, _text
from html_verify_policy_gate import _issue_126_initial_rss_exception


def _require_v2_memory_policy(
    bundle: Bundle, expected: JsonObject, result: JsonObject,
    paths: list[Path], *, non_comparable: bool,
    root: Path | None = None,
    policy_version: str | None = None,
    assessment_sink: list[JsonObject] | None = None,
    exception_sink: list[JsonObject] | None = None,
    policy_sink: list[JsonObject] | None = None,
    allow_rejected: bool = False,
) -> bool:
    if "memoryPolicy" not in result:
        return False
    retention_ref = _object(expected.get("memoryRetentionRef"), "memory retention reference")
    saved = _object(result["memoryPolicy"], "memory policy")
    from html_performance_memory_evidence import (
        evaluate_candidate_only,
        evaluate_paired,
    )
    from html_performance_memory_policy import SUPPORTED_POLICY_VERSIONS
    from html_performance_retention_evidence import read_retained_rss

    retained = read_retained_rss(bundle, expected)
    original_version = _text(saved.get("version"), "saved memory policy version")
    require(original_version in SUPPORTED_POLICY_VERSIONS,
            "unsupported saved memory policy version")
    evaluator = evaluate_candidate_only if non_comparable else evaluate_paired
    canonical = evaluator(paths, expected, retained, policy_version=original_version)
    require(saved == canonical, "saved memory policy differs from authenticated evidence")
    requested = original_version if policy_version is None else policy_version
    require(requested in SUPPORTED_POLICY_VERSIONS, "unsupported memory policy version")
    if requested != original_version:
        canonical = evaluator(paths, expected, retained, policy_version=requested)
    if policy_sink is not None:
        policy_sink.append(canonical)
    accepted = (canonical.get("candidateRetentionPass") is True if non_comparable
                else canonical.get("policyPass") is True)
    exception_applied = False
    if not accepted and not non_comparable and root is not None:
        exception_applied = _issue_126_initial_rss_exception(
            bundle, root, expected, paths, canonical, retained, requested,
        )
        accepted = exception_applied
    if exception_applied and exception_sink is not None:
        catalog = _object(expected.get("catalogCondition"), "memory catalog condition")
        exception_sink.append({
            "issue": 126,
            "conditionId": _text(catalog.get("condition_id"), "memory condition id"),
            "phase": "cold_open",
            "originalPolicyPass": False,
            "policySha256": _v3_json_digest(canonical),
            "retentionSha256": _text(retention_ref.get("sha256"), "retention SHA"),
            "bundleManifestSha256": sha256(bundle.directory / "bundle.json"),
        })
    if assessment_sink is not None:
        catalog = _object(expected.get("catalogCondition"), "memory catalog condition")
        retention_sha = _text(retention_ref.get("sha256"), "retention SHA")
        digest(retention_sha)
        assessment_sink.append({
            "conditionId": _text(catalog.get("condition_id"), "memory condition id"),
            "version": requested, "policySha256": _v3_json_digest(canonical),
            "retentionSha256": retention_sha,
            "originalPolicyVersion": original_version,
            "originalPolicySha256": _v3_json_digest(saved),
        })
    if allow_rejected:
        return accepted
    if non_comparable:
        require(accepted,
                "candidate retained memory regression")
    else:
        require(accepted, "paired time/memory regression")
    return True
