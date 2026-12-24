"""Identify the reviewed HTML procedures, versions, and repository owner."""
from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path

import html_performance_memory_policy as memory_policy
from shared_native_coverage import native_coverage_import_path, require_native_coverage_module
import verify_html_performance_evidence as gate

with native_coverage_import_path() as shared_release:
    import local_macos_evidence as mac
    import verify_completed_release_context as completed_release
    require_native_coverage_module(shared_release, mac)
    require_native_coverage_module(shared_release, completed_release)

OWNER_ROOT = Path(__file__).resolve().parents[2]
OWNER_WORKFLOW = OWNER_ROOT / gate.OWNER_WORKFLOW_PATH
OWNER_WORKFLOW_SHA256 = "83cd58da45d369db1c71e94b77752140a02fa5ff828ac1c844fc156a3168e603"
OWNER_ACTIONS = {
    "html-performance-capture": "9ce0ebfc91b16775cff0720ec343a72384615145d256dfa1812b326087ddf098",
    "html-performance-setup": "a80b17abbeac784f0796b837322ec288458db974994a996cb671f6f5fd5c6687",
    "html-release-preflight": "de926213126d95397e1f3805bbb78b5e8fbeee0e43ed59672a1527c09cd711d1",
    "html-visual": "226538fe3e7e74c3fd149baec322a193f5dcf8b96c9953d676daf6f97c45740f",
}
MARKER = "<!-- krr-local-html-performance:v1 -->"
SCHEMA = "krr-local-html-performance-v2"
COMMAND = "verify_html_performance_evidence.verify"
REUSE_COMMAND = "html_performance_source_reuse_cli.verify_reuse_request"
VISUAL_COMMAND = "catalog-stage90-validate-captures"
VISUAL_KIND = "v0.4.24-visual-v1"
DEFERRED_VISUAL_KIND = "v0.4.25-visual-v1"
V026_VISUAL_KIND = "v0.4.26-visual-v1"
VISUAL_KINDS = (VISUAL_KIND, DEFERRED_VISUAL_KIND, V026_VISUAL_KIND)
VISUAL_OBSERVER_SHA256 = "031c93c5e822ffd8d22121bb41ed139fb6fcc4e96f6aa1f43ea31ec36fb9242c"


def owner_workflow_supported() -> bool:
    if not mac.workflow_scope_supported(OWNER_WORKFLOW, expected_sha256=OWNER_WORKFLOW_SHA256):
        return False
    for name, expected in OWNER_ACTIONS.items():
        path = OWNER_ROOT / ".github/actions" / name / "action.yml"
        if path.resolve() != path or not mac.workflow_scope_supported(path, expected_sha256=expected):
            return False
    return True


def _memory_policy_versions() -> tuple[str, str]:
    from html_performance_fixed_memory import POLICY_VERSION

    return memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION, POLICY_VERSION


def _validate_owner_pr(
    value: object, repository: str, number: int, *, merge_head: str | None = None,
) -> tuple[str, str]:
    return mac.validate_pr(
        value, repository, number, merge_head=merge_head, base_ref=gate.OWNER_BASE_BRANCH,
    )


def scope(workflow_sha: str) -> str:
    return mac.sha256_bytes(mac.canonical({"schema": SCHEMA, "command": COMMAND,
                                          "workflow_sha256": workflow_sha}))


def visual_scope(workflow_sha: str, verification_kind: str = VISUAL_KIND) -> str:
    scope = {"schema": SCHEMA, "command": VISUAL_COMMAND, "workflow_sha256": workflow_sha}
    if verification_kind != VISUAL_KIND:
        scope["verification_kind"] = verification_kind
    return mac.sha256_bytes(mac.canonical(scope))


def visual_kind_for_version(version: str) -> str:
    if version == "0.4.24":
        return VISUAL_KIND
    if version not in ("0.4.25", "0.4.26"):
        raise mac.EvidenceError("visual evidence is limited to v0.4.24 and deferred v0.4.25/v0.4.26")
    mode = subprocess.run(
        ["bash", str(OWNER_ROOT / "scripts/release/html-performance-publication-mode.sh"), version],
        cwd=OWNER_ROOT, text=True, capture_output=True, check=True,
    ).stdout.strip()
    if mode != "deferred-to-issue-106":
        raise mac.EvidenceError(f"v{version} visual evidence requires deferred HTML performance policy")
    return DEFERRED_VISUAL_KIND if version == "0.4.25" else V026_VISUAL_KIND


def valid_macos_version(value: object) -> bool:
    if not isinstance(value, str) or re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", value) is None:
        return False
    return int(value.split(".", 1)[0]) > 0


def workspace_version() -> str:
    with (OWNER_ROOT / "Cargo.toml").open("rb") as cargo:
        version = tomllib.load(cargo)["package"]["version"]
    if not isinstance(version, str):
        raise mac.EvidenceError("workspace version is invalid")
    return version
