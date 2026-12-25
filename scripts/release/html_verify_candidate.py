from __future__ import annotations

import importlib
from collections.abc import Sequence
from pathlib import Path

import html_performance_owner_lock
import html_performance_reference as reference_domain
from html_verify_baseline import baseline_arm_id
from html_verify_build_proof import _validate_build_proof
from html_verify_bundle import Bundle
from html_verify_contract_constants import LOCK_SHA, REFERENCE_PARENT_ARM_ID
from html_verify_fields import GitQuery, JsonObject
from html_verify_git import git, read_json
from html_verify_guard import digest, require, sha256
from html_verify_historical_build import HistoricalBuildReader
from html_verify_json_fields import _object, _text
from html_verify_live import fixed_source_pair


def validate_candidate_build_proof(directory: Path, root: Path, bundle_manifest_sha256: str,
                                   artifact_path: str, artifact_sha256: str, *,
                                   git_query: GitQuery | None = None) -> JsonObject:
    digest(bundle_manifest_sha256)
    require(sha256(directory / "bundle.json") == bundle_manifest_sha256,
            "bundle manifest SHA differs from managed pin")
    bundle = Bundle(directory)
    reference = bundle.relative_reference(artifact_path, artifact_sha256)
    proof = read_json(bundle.file(reference))
    proof_lock_sha = _text(proof.get("lockSha256"), "build artifact lock SHA")
    digest(proof_lock_sha)
    owner_lock = (None if proof_lock_sha == LOCK_SHA
                  else html_performance_owner_lock.admit_owner_harness_lock(root))
    require(owner_lock is None or proof_lock_sha == owner_lock[1], "unapproved owner harness lock")
    result = _validate_build_proof(bundle, root, reference, "candidate", git_query=git_query,
                                   owner_lock=owner_lock)
    return {"binarySha256": result["binarySha256"], "sourceHead": result["head"],
            "sourceSnapshotSha256": result["sourceSnapshotSha256"], "lockSha256": result["lockSha256"],
            "buildArtifactSha256": result["buildArtifactSha256"],
            "cargoExecutableSha256": result["cargoExecutableSha256"]}


def _validate_reference_parent_wrapper(bundle: Bundle, root: Path, expected: JsonObject, *,
                                       git_query: GitQuery | None = None) -> JsonObject:
    """Validate the retained candidate proof through the explicit parent-reference wrapper."""
    contract = _object(expected.get("referenceParent"), "reference parent contract")
    wrapper_ref = _object(contract.get("wrapperRef"), "reference parent wrapper reference")
    wrapper = bundle.file(wrapper_ref)
    helper = importlib.import_module("html_performance_reference")
    def query(path: Path, args: Sequence[str]) -> str:
        return git(path, *args, git_query=git_query)
    before = bundle.json(fixed_source_pair(expected)["before"])
    measured_head = _text(before.get("head"), "measured source HEAD")
    selection = helper.active_reference_at_commit(root, measured_head, query, allow_legacy_missing=True)
    if selection is None:
        require(baseline_arm_id(expected) == REFERENCE_PARENT_ARM_ID, "legacy reference role differs")
        proof = helper.load_reference_parent_proof(
            wrapper, root, git_query=query,
            file_resolver=lambda value, _label: bundle.file(value),
        )
    else:
        require(baseline_arm_id(expected) == "reference-history-" + selection.record_id,
                "active reference role differs")
        wrapper_data = read_json(wrapper)
        historical = HistoricalBuildReader(bundle, wrapper_data.get("sourceBundleManifest"), selection)
        def resolve(value: object, label: str) -> Path:
            if label in {"source bundle manifest", "verifier stdout"}:
                return bundle.file(value)
            return historical.file(value)
        def validate(reference: object, selected: reference_domain.ActiveReference) -> JsonObject:
            return _validate_build_proof(historical, root, reference, "candidate",
                                         git_query=git_query, historical_reference=selected)
        proof = helper.load_history_reference_proof(wrapper, selection, file_resolver=resolve,
                                                    validate_build=validate)
        extra = tuple(helper.FilePin(path, checksum) for path, checksum in historical.used.items())
        proof = proof._replace(dependency_refs=proof.dependency_refs + extra)
        require({key: value for key, value in contract.items() if key != "wrapperRef"}
                == helper.reference_parent_contract(proof), "history reference contract differs")
    arm = _object(_object(expected["arms"], "expected arms")[baseline_arm_id(expected)], "reference parent arm")
    require(arm["binary_sha256"] == proof.binary_sha256
            and arm["source_snapshot_sha256"] == proof.source_snapshot_sha256
            and arm["lock_sha256"] == proof.lock_sha256,
            "reference parent expected arm differs")
    return {"arm": "baseline", "binarySha256": proof.binary_sha256,
            "head": proof.head, "sourceSnapshotSha256": proof.source_snapshot_sha256,
            "lockSha256": proof.lock_sha256,
            "buildArtifactSha256": proof.wrapper_sha256,
            "cargoExecutableSha256": proof.cargo_sha256,
            "originalBuildArtifactSha256": proof.original_build_artifact_sha256,
            "dependencyRefs": [{"path": pin.logical_path, "sha256": pin.sha256}
                               for pin in proof.dependency_refs]}
