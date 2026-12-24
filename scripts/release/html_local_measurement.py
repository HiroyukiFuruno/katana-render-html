"""Collect local HTML timing and memory evidence from authenticated measurements."""
from __future__ import annotations

import importlib.metadata
import platform
from pathlib import Path
from typing import cast

from html_local_contract import (
    COMMAND, OWNER_ROOT, OWNER_WORKFLOW, REUSE_COMMAND, SCHEMA,
    _validate_owner_pr, mac, owner_workflow_supported, scope, valid_macos_version,
)
import html_performance_memory_policy as memory_policy
import html_performance_source_reuse_cli as reuse_cli
from html_performance_python_identity import installed_identity
import verify_html_performance_evidence as gate


def require_measurement_host(directory: Path, host_platform: str) -> None:
    bundle = gate.Bundle(directory)
    attempts = gate._objects(bundle.manifest.get("attempts"), "performance attempts")
    gate.require(len(attempts) == 84, "measurement host requires all 84 conditions")
    for attempt in attempts:
        expected = bundle.json(attempt["expected"])
        endpoint = gate._object(expected.get("endpointRefs"), "measurement endpoints")
        before = bundle.json(endpoint.get("before"))
        tools = gate._object(before.get("toolContext"), "measurement tool context")
        manifest = bundle.json(attempt["pairManifest"])
        gate.require(tools.get("platform") == host_platform and manifest.get("platform") == host_platform,
                     "measurement platform differs from current host")


def collect(repository: str, number: int, directory: Path,
            reuse_request: Path | None = None) -> dict[str, object]:
    with mac.repository_scope(OWNER_ROOT, OWNER_WORKFLOW):
        return _collect(repository, number, directory, reuse_request)


def _collect(repository: str, number: int, directory: Path,
             reuse_request: Path | None) -> dict[str, object]:
    os_version = mac.macos_product_version()
    if platform.system() != "Darwin" or platform.machine() != "arm64" or not valid_macos_version(os_version):
        raise mac.EvidenceError("local collection requires macOS Apple Silicon")
    host_platform = platform.platform()
    mac.require_standard_index_flags()
    if mac.git_status() or not owner_workflow_supported():
        raise mac.EvidenceError("source or workflow is not eligible")
    head = mac.run_git("rev-parse", "HEAD")
    source = mac.head_worktree_bytes_digest(head)
    workflow_sha = mac.workflow_digest()
    token = mac.gh_token()
    owner = mac.canonical_owner(mac.api_request(token, "GET", f"repos/{repository}"), repository)
    login = mac.api_request(token, "GET", "user")
    login_name = login.get("login") if isinstance(login, dict) else None
    if not isinstance(login_name, str) or login_name.lower() != owner.lower():
        raise mac.EvidenceError("repository owner required")
    pr_path = f"repos/{repository}/pulls/{number}"
    base, pr_head = _validate_owner_pr(mac.api_request(token, "GET", pr_path), repository, number)
    if head != pr_head or mac.run_git("merge-base", base, head) != base:
        raise mac.EvidenceError("PR source differs")
    manifest_sha = gate.sha256(directory / "bundle.json")
    runtime_identity = installed_identity("1.18.1", "2.5.4")
    eligibility_sha: str | None = None
    verification_kind: str | None = None
    measured_head = head
    if reuse_request is None:
        result = gate.verify(directory, OWNER_ROOT,
                             memory_policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION)
    else:
        eligibility_sha = gate.sha256(reuse_request)
        reuse_result = reuse_cli.verify_reuse_request(
            reuse_request, OWNER_ROOT, expected_measured_dir=directory,
            expected_measured_manifest_sha256=manifest_sha,
            expected_request_sha256=eligibility_sha,
            memory_policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION,
        )
        gate.require(reuse_result.get("reuseEligibility") is True
                     and reuse_result.get("eligibleHead") == head,
                     "reuse eligibility does not match PR head")
        measured_head = gate._text(reuse_result.get("measuredHead"), "measured HEAD")
        gate.require(mac.SHA_RE.fullmatch(measured_head) is not None
                     and gate.Bundle(directory).manifest.get("head") == measured_head,
                     "reuse measured bundle head differs")
        reuse_kind = reuse_result.get("reuseKind")
        gate.require(reuse_kind in (None, *reuse_cli.ARTIFACT_REUSE_KINDS),
                     "unsupported reuse kind")
        verification_kind = ("documentation-source-reuse-v1" if reuse_kind is None
                             else cast(str, reuse_kind))
        result = gate._object(reuse_result.get("measuredResult"), "measured formal result")
        gate._require_formal_release_result(result)
        gate.require(gate.sha256(reuse_request) == eligibility_sha, "reuse request changed")
    gate._require_cli_current_memory(result, reused=False)
    if installed_identity("1.18.1", "2.5.4") != runtime_identity:
        raise mac.EvidenceError("scientific runtime changed during verification")
    require_measurement_host(directory, host_platform)
    if (result.get("head") != measured_head or result.get("conditions") != 84
            or result.get("candidateConditions") != 84 or result.get("checks") != 1680):
        raise mac.EvidenceError("formal HTML84 result differs")
    mac.require_standard_index_flags()
    if (mac.git_status() or mac.run_git("rev-parse", "HEAD") != head
            or mac.head_worktree_bytes_digest(head) != source or mac.workflow_digest() != workflow_sha
            or not owner_workflow_supported() or gate.sha256(directory / "bundle.json") != manifest_sha
            or mac.macos_product_version() != os_version or platform.platform() != host_platform
            or (reuse_request is not None and gate.sha256(reuse_request) != eligibility_sha)
            or _validate_owner_pr(mac.api_request(token, "GET", pr_path), repository, number) != (base, head)
            or not mac.base_is_merged(mac.api_request(token, "GET", f"repos/{repository}/compare/{base}...{head}"), base)):
        raise mac.EvidenceError("source or PR changed during verification")
    projection: dict[str, object] = {"schema": SCHEMA, "repository": repository, "pull_request": number,
            "base_sha": base, "head_sha": head, "workflow_sha256": workflow_sha,
            "scope_sha256": scope(workflow_sha), "completed_at": mac.utc_now(),
            "command": REUSE_COMMAND if reuse_request is not None else COMMAND,
            "bundle_manifest_sha256": manifest_sha, "result_sha256": mac.sha256_bytes(mac.canonical(result)),
            "conditions": 84, "candidate_conditions": 84, "checks": 1680,
            "memory_policy_version": result["memoryPolicyVersion"],
            "formal_pass": True, "platform": "macos-arm64", "os_version": os_version,
            "tools": {"python": platform.python_version(), "scipy": importlib.metadata.version("scipy"),
                      "runtime_sha256": runtime_identity}}
    if reuse_request is not None:
        projection.update({"verification_kind": verification_kind, "measured_head": measured_head,
                           "eligibility_sha256": eligibility_sha})
    return projection
