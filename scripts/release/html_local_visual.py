"""Validate the observed frames from a visual-only release."""
from __future__ import annotations

import json
import platform
import subprocess
from pathlib import Path

from html_local_contract import (
    OWNER_ROOT, OWNER_WORKFLOW, SCHEMA, VISUAL_COMMAND, VISUAL_OBSERVER_SHA256,
    _validate_owner_pr, mac, owner_workflow_supported, visual_kind_for_version,
    visual_scope, workspace_version,
)
import verify_html_performance_evidence as gate


def _record(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise mac.EvidenceError(f"{label} is invalid")
    return value


def _sha(value: object, label: str) -> str:
    if not isinstance(value, str) or not mac.is_sha256(value):
        raise mac.EvidenceError(f"{label} SHA is invalid")
    return value


def _current_source_digest() -> str:
    result = subprocess.run(
        ["bun", "scripts/html/native-source-manifest.ts", "--root", str(OWNER_ROOT)],
        cwd=OWNER_ROOT, text=True, capture_output=True, check=True,
    )
    return _sha(_record(json.loads(result.stdout), "current source manifest").get("digest"), "current source")


def validate_visual(manifest_path: Path, plan_path: Path) -> dict[str, object]:
    """Accept only the independent validator result, bound to current source and observer."""
    manifest_sha, plan_sha = gate.sha256(manifest_path), gate.sha256(plan_path)
    manifest = _record(json.loads(manifest_path.read_text(encoding="utf8")), "visual capture manifest")
    before = _record(manifest.get("producerContext"), "visual producer context")
    after = _record(manifest.get("producerContextAfter"), "visual producer context after")
    host = {"release": platform.release(), "version": platform.version()}
    if before.get("os") != host or after.get("os") != host:
        raise mac.EvidenceError("visual capture host differs from current macOS")
    source = _sha(_record(before.get("sourceManifest"), "visual source manifest").get("digest"), "visual source")
    if source != _sha(_record(after.get("sourceManifest"), "visual source manifest after").get("digest"), "visual source after") or source != _current_source_digest():
        raise mac.EvidenceError("visual capture source differs from current HEAD")
    conditions = manifest.get("conditions")
    if not isinstance(conditions, list) or len(conditions) != 84:
        raise mac.EvidenceError("visual capture does not contain 84 conditions")
    for condition in conditions:
        row = _record(condition, "visual condition")
        receipt_path = row.get("chromeReceiptPath")
        if not isinstance(receipt_path, str):
            raise mac.EvidenceError("visual condition receipt is absent")
        receipt_bytes = Path(receipt_path).read_bytes()
        if mac.sha256_bytes(receipt_bytes) != row.get("chromeReceiptSha256"):
            raise mac.EvidenceError("visual condition receipt SHA differs")
        receipt = _record(json.loads(receipt_bytes), "visual Chrome receipt")
        if receipt.get("browserExecutableSha256") != VISUAL_OBSERVER_SHA256:
            raise mac.EvidenceError("visual capture observer differs from CI pin")
    completed = subprocess.run(
        ["bun", "scripts/html/fidelity-acceptance-cli.ts", VISUAL_COMMAND,
         str(manifest_path), str(plan_path)],
        cwd=OWNER_ROOT, text=True, capture_output=True, check=True,
    )
    result = _record(json.loads(completed.stdout), "visual validation result")
    validated_conditions = result.get("conditions")
    if (result.get("schema") != "krr-html84-independent-stage90-validation-v1" or
            result.get("acceptance") is not True or result.get("threshold") != 90 or
            result.get("fontIdentityEquivalence") != "established" or
            not isinstance(validated_conditions, list) or len(validated_conditions) != 84 or
            result.get("manifestSha256") != manifest_sha or result.get("planSha256") != plan_sha or
            gate.sha256(manifest_path) != manifest_sha or gate.sha256(plan_path) != plan_sha):
        raise mac.EvidenceError("visual validation did not establish all HTML84 conditions")
    return {"capture_manifest_sha256": manifest_sha, "plan_sha256": plan_sha,
            "source_digest": source, "result_sha256": mac.sha256_bytes(mac.canonical(result)),
            "accepted_conditions": 84, "threshold": 90, "font_identity_equivalence": "established"}


def collect_visual(repository: str, number: int, manifest: Path, plan: Path) -> dict[str, object]:
    with mac.repository_scope(OWNER_ROOT, OWNER_WORKFLOW):
        return _collect_visual(repository, number, manifest, plan)


def _collect_visual(repository: str, number: int, manifest: Path, plan: Path) -> dict[str, object]:
    os_version = mac.macos_product_version()
    if platform.system() != "Darwin" or platform.machine() != "arm64" or mac.macos_major(os_version) != 27:
        raise mac.EvidenceError("visual collection requires macOS Apple Silicon 27")
    mac.require_standard_index_flags()
    if mac.git_status() or not owner_workflow_supported():
        raise mac.EvidenceError("source or workflow is not eligible")
    visual_kind = visual_kind_for_version(workspace_version())
    head = mac.run_git("rev-parse", "HEAD")
    source = mac.head_worktree_bytes_digest(head)
    workflow_sha = mac.workflow_digest()
    token = mac.gh_token()
    owner = mac.canonical_owner(mac.api_request(token, "GET", f"repos/{repository}"), repository)
    login = mac.api_request(token, "GET", "user")
    if not isinstance(login, dict) or login.get("login", "").lower() != owner.lower():
        raise mac.EvidenceError("repository owner required")
    base, pr_head = _validate_owner_pr(mac.api_request(token, "GET", f"repos/{repository}/pulls/{number}"), repository, number)
    if head != pr_head or mac.run_git("merge-base", base, head) != base:
        raise mac.EvidenceError("PR source differs")
    proof = validate_visual(manifest.resolve(), plan.resolve())
    if (mac.git_status() or mac.run_git("rev-parse", "HEAD") != head or mac.macos_product_version() != os_version or
            mac.head_worktree_bytes_digest(head) != source or mac.workflow_digest() != workflow_sha or
            _validate_owner_pr(mac.api_request(token, "GET", f"repos/{repository}/pulls/{number}"), repository, number) != (base, head)):
        raise mac.EvidenceError("source or PR changed during visual verification")
    return {"schema": SCHEMA, "repository": repository, "pull_request": number, "base_sha": base,
            "head_sha": head, "workflow_sha256": workflow_sha, "scope_sha256": visual_scope(workflow_sha, visual_kind),
            "completed_at": mac.utc_now(), "command": VISUAL_COMMAND, "verification_kind": visual_kind,
            "platform": "macos-arm64", "os_version": os_version, **proof}
