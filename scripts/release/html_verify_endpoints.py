from __future__ import annotations

import hashlib
import json
import os
import stat
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from html_verify_bundle import Bundle
from html_verify_committed import committed_records
from html_verify_contract_constants import HARNESS_ROOT
from html_verify_execution_inputs import execution_binary_refs
from html_verify_fields import GitQuery, JsonObject
from html_verify_git import git
from html_verify_guard import require
from html_verify_json_fields import _array, _object, _text
from html_verify_live import fixed_source_pair


def _v3_origin_and_endpoints(
    bundle: Bundle, root: Path, expected: JsonObject, result: JsonObject,
    before: JsonObject, end: JsonObject, *, git_query: GitQuery | None,
) -> tuple[object, JsonObject]:
    from html_performance_remote_evidence import (
        validate_fixed_epoch_candidate_origin_reader,
    )
    from html_performance_source_reuse import SourceReuseContext

    require(before.get("schema") == end.get("schema") == "krr-html-performance-context-epoch-v3",
            "v3 endpoint schema differs")
    origin = _object(before.get("epochOrigin"), "v3 epoch origin")
    require(origin == end.get("epochOrigin"), "v3 epoch origin changed")
    manifest = _object(origin.get("bundleManifest"), "v3 origin bundle manifest")
    artifact = _object(origin.get("artifact"), "v3 origin artifact")
    manifest_path = Path(_text(manifest.get("path"), "v3 origin manifest path"))
    require(manifest_path.is_absolute() and manifest_path.name == "bundle.json",
            "v3 origin manifest path differs")
    bundle.file(manifest)
    bundle.file(artifact)
    fixed = validate_fixed_epoch_candidate_origin_reader(
        bundle, root, manifest, artifact, _text(origin.get("head"), "v3 origin HEAD"),
        git_query=git_query,
    )
    source_pair = fixed_source_pair(expected)
    candidate = _object(_object(expected.get("arms"), "v3 arms").get("candidate"), "v3 candidate")
    require(origin.get("source") == source_pair.get("before")
            and origin.get("snapshot") == source_pair.get("snapshot")
            and origin.get("binarySha256") == fixed.binary_sha256
            and origin.get("lockSha256") == fixed.lock_sha256
            and artifact == candidate.get("build_artifact_ref")
            and candidate.get("binary_sha256") == fixed.binary_sha256
            and candidate.get("source_snapshot_sha256") == fixed.snapshot_sha256
            and candidate.get("lock_sha256") == fixed.lock_sha256,
            "v3 origin source or worker differs")
    source_before = bundle.json(source_pair["before"])
    require(source_before.get("head") == fixed.head, "v3 origin source HEAD differs")
    records = committed_records(root, fixed.head, git_query=git_query)
    current = git(root, "rev-parse", "HEAD", git_query=git_query).strip()
    reuse = SourceReuseContext(fixed.head, current, records, (), True)
    proof = bundle.json(artifact)
    candidate_build: JsonObject = {"head": fixed.head, "binarySha256": fixed.binary_sha256,
        "sourceSnapshotSha256": fixed.snapshot_sha256, "lockSha256": fixed.lock_sha256,
        "buildArtifactSha256": fixed.artifact_sha256,
        "cargoExecutableSha256": fixed.cargo_sha256, "rustcExecutableSha256": fixed.rustc_sha256}
    for key in ("buildEnvironmentSha256", "toolVersions", "cargoConfigPins", "cargoLauncher",
                "rustcLauncher", "guardPython"):
        require(key in proof, "v3 candidate build environment is incomplete")
        candidate_build[key] = proof[key]
    mapping = {"sourceBeforeEqualsEnd": "liveCheckout", "inputsBeforeEqualsEnd": "inputs",
               "registryBeforeEqualsEnd": "registry", "cacheBeforeEqualsEnd": "cache",
               "cacheUnionBeforeEqualsEnd": "cacheUnion", "cacheUnionScopeRestored": "scope",
               "configBeforeEqualsEnd": "config", "preferenceBeforeEqualsEnd": "preference",
               "toolContextBeforeEqualsEnd": "toolContext"}
    for flag, field in mapping.items():
        require(field in before and field in end and type(result.get(flag)) is bool
                and result[flag] == (before[field] == end[field]), "v3 endpoint flag differs")
        if field not in {"liveCheckout", "registry", "cache", "cacheUnion"}:
            require(before[field] == end[field], "v3 runtime endpoint changed")
    require(before.get("workerEnvironment") == end.get("workerEnvironment")
            and before.get("systemWorkers") == end.get("systemWorkers"),
            "v3 worker boundary changed")
    for endpoint in (before, end):
        require(endpoint.get("cacheUnion") == {"registry": endpoint.get("registry"),
                                               "target": endpoint.get("cache")},
                "v3 cache inventory differs")
    return reuse, candidate_build


def _v3_worker_observations(bundle: Bundle, expected: JsonObject, context: JsonObject,
                            builds: Mapping[str, JsonObject]) -> None:
    import local_macos_tool_provenance as provenance

    workers = _object(context.get("systemWorkers"), "v3 system workers")
    binaries = execution_binary_refs(bundle, expected, builds)
    require(set(workers) == set(binaries) == {"baseline", "candidate"},
            "v3 system worker roles differ")
    tool = _object(context.get("toolContext"), "v3 tool context")
    for role, pin in binaries.items():
        observed = _object(workers[role], "v3 worker observation")
        require(set(observed) == {"schema", "worker", "stamp", "platform", "environment_sha256"}
                and observed.get("schema") == "krr-html-system-only-worker-observation-v1"
                and observed.get("worker") == pin and observed.get("platform") == tool.get("platform")
                and observed.get("environment_sha256") == tool.get("environmentSha256"),
                "v3 worker observation differs")
        stamp = _array(observed.get("stamp"), "v3 worker stamp")
        require(len(stamp) == 6 and all(type(item) is int and item >= 0 for item in stamp)
                and stat.S_ISREG(cast(int, stamp[2])) and cast(int, stamp[3]) > 0,
                "v3 worker stamp differs")
        data = bundle.file(pin).read_bytes()
        parsed = provenance._native_dependencies(data)
        require(parsed is not None, "v3 worker is not supported Mach-O")
        if parsed is None:
            raise ValueError("v3 worker is not supported Mach-O")
        dependencies, rpaths = parsed
        require(not rpaths and all(dependency.startswith(("/usr/lib/", "/System/Library/"))
                                   and os.path.normpath(dependency) == dependency
                                   for dependency in dependencies),
                "v3 worker has non-system dependencies or rpaths")
    worker_env = _object(context.get("workerEnvironment"), "v3 worker environment")
    metadata = _object(worker_env.get("metadata"), "v3 worker metadata")
    snapshot = _object(fixed_source_pair(expected).get("snapshot"), "v3 source snapshot")
    require(set(worker_env) == {"schema", "baseEnvironmentSha256", "metadata",
                                "nonMetadataEnvironmentSha256", "nonMetadataKeyNames",
                                "nonMetadataKeyNamesSha256"}
            and worker_env.get("schema") == "krr-html-performance-worker-environment-contract-v1"
            and worker_env.get("baseEnvironmentSha256") == tool.get("environmentSha256")
            and metadata == {"KRR_PERF_RUSTC": "toolContext.rustc",
                             "KRR_PERF_CARGO": "toolContext.cargo",
                             "KRR_PERF_ENVIRONMENT_SHA256": "before-context-sha256",
                             "KRR_PERF_LOCK_PATH": str(Path(_text(
                                 _object(context["liveCheckout"], "live checkout")["root"],
                                 "live root")) / HARNESS_ROOT / "Cargo.lock"),
                             "KRR_PERF_SOURCE_SNAPSHOT_PATH": snapshot.get("path")},
            "v3 worker environment contract differs")


def _v3_json_digest(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf8")).hexdigest()
