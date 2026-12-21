from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import cast

from html_verify_bundle import Bundle
from html_verify_endpoints import _v3_json_digest
from html_verify_fields import JsonObject
from html_verify_guard import digest, require
from html_verify_json_fields import _array, _object, _objects, _text
from html_verify_noncomparable import _validated_noncomparable_attempt_lifecycle
from html_verify_numbers import _integer
from html_verify_worker import _validate_worker_lifecycle_identity


def _v3_process_stamp(value: object, worker: JsonObject, stamp: list[object]) -> None:
    identity = _object(value, "v3 worker binary identity")
    require(set(identity) == {"path", "sha256", "size", "device", "inode", "mode", "mtimeNs", "ctimeNs"}
            and identity.get("path") == worker.get("path")
            and identity.get("sha256") == worker.get("sha256"), "v3 worker binary identity differs")
    fields: list[int] = []
    for key in ("device", "inode", "mode", "size", "mtimeNs", "ctimeNs"):
        value = identity.get(key)
        if key in {"mtimeNs", "ctimeNs"} and isinstance(value, str):
            require(re.fullmatch(r"0|[1-9][0-9]*", value) is not None,
                    "v3 worker identity timestamp differs")
            value = int(value)
        require(type(value) is int and value >= 0, "v3 worker identity number differs")
        fields.append(cast(int, value))
    require(fields == stamp, "v3 worker execution stamp differs from observed boundary")


def validate_worker_runtime_environment(
    execution: JsonObject, *, non_metadata_environment_sha: str,
    metadata_values: Mapping[str, object], non_metadata_key_names: Sequence[str] | None = None,
    expected_environment_sha: str | None = None,
) -> str:
    """Check one execution against independently authenticated environment inputs."""
    metadata_keys = sorted(("KRR_PERF_RUSTC", "KRR_PERF_CARGO", "KRR_PERF_ENVIRONMENT_SHA256",
                            "KRR_PERF_LOCK_PATH", "KRR_PERF_SOURCE_SNAPSHOT_PATH"))
    require(set(metadata_values) == set(metadata_keys)
            and all(isinstance(value, str) and bool(value) for value in metadata_values.values()),
            "v3 metadata values differ")
    digest(non_metadata_environment_sha)
    names = _array(execution.get("keyNames"), "v3 worker environment keys")
    require(all(isinstance(name, str) and bool(name) for name in names)
            and names == sorted(set(cast(list[str], names)))
            and set(metadata_keys) <= set(cast(list[str], names)),
            "v3 worker process environment differs")
    base_names = [name for name in cast(list[str], names) if name not in metadata_keys]
    require(non_metadata_key_names is None or base_names == list(non_metadata_key_names),
            "v3 worker process environment differs")
    actual_environment_sha = _text(execution.get("actualEnvironmentSha256"), "v3 worker environment SHA")
    digest(actual_environment_sha)
    require(expected_environment_sha is None or actual_environment_sha == expected_environment_sha,
            "v3 actual worker environment changed")
    require(execution.get("keyNamesSha256") == _v3_json_digest(names)
            and execution.get("nonMetadataEnvironmentSha256") == non_metadata_environment_sha
            and execution.get("metadataKeys") == metadata_keys
            and execution.get("metadataValuesSha256") == _v3_json_digest(dict(metadata_values)),
            "v3 worker process environment differs")
    return actual_environment_sha


def validate_v3_worker_runtime_execution(
    expected: JsonObject, context: JsonObject, role: str, attempt: JsonObject,
    lifecycle: JsonObject, *, expected_environment_sha: str | None = None,
) -> str:
    """Authenticate one worker execution; caller validates lifecycle role and argv."""
    require(role in {"baseline", "candidate"}, "v3 worker role differs")
    workers = _object(context.get("systemWorkers"), "v3 system workers")
    environment = _object(context.get("workerEnvironment"), "v3 worker environment")
    base_names = _array(environment.get("nonMetadataKeyNames"), "v3 base environment keys")
    require(all(isinstance(name, str) and name for name in base_names)
            and base_names == sorted(set(cast(list[str], base_names)))
            and environment.get("nonMetadataKeyNamesSha256") == _v3_json_digest(base_names),
            "v3 base environment keys differ")
    base_sha = environment.get("nonMetadataEnvironmentSha256")
    digest(base_sha)
    metadata_keys = sorted(("KRR_PERF_RUSTC", "KRR_PERF_CARGO", "KRR_PERF_ENVIRONMENT_SHA256",
                            "KRR_PERF_LOCK_PATH", "KRR_PERF_SOURCE_SNAPSHOT_PATH"))
    require(not set(cast(list[str], base_names)).intersection(metadata_keys),
            "v3 base metadata keys overlap")
    metadata = _object(environment.get("metadata"), "v3 metadata roles")
    provenance = _object(expected.get("provenance"), "v3 provenance")
    before_ref = _object(_object(expected.get("endpointRefs"), "v3 endpoints").get("before"),
                         "v3 before endpoint")
    values = {"KRR_PERF_RUSTC": provenance.get("rustc"),
              "KRR_PERF_CARGO": provenance.get("cargo"),
              "KRR_PERF_ENVIRONMENT_SHA256": before_ref.get("sha256"),
              "KRR_PERF_LOCK_PATH": metadata.get("KRR_PERF_LOCK_PATH"),
              "KRR_PERF_SOURCE_SNAPSHOT_PATH": metadata.get("KRR_PERF_SOURCE_SNAPSHOT_PATH")}
    require(all(isinstance(value, str) and bool(value) for value in values.values()),
            "v3 metadata values differ")
    observed = _object(workers.get(role), "v3 worker boundary observation")
    pin = _object(observed.get("worker"), "v3 worker pin")
    stamp = _array(observed.get("stamp"), "v3 worker stamp")
    require(attempt.get("workerStarted") is True
            and attempt.get("binarySha256Before") == pin.get("sha256")
            and attempt.get("binarySha256After") == pin.get("sha256"),
            "v3 worker attempt binary differs")
    execution = _object(attempt.get("runtimeExecution"), "v3 worker runtime execution")
    require(execution == lifecycle.get("runtimeExecution")
            and set(execution) == {"schema", "binaryIdentityBefore", "binaryIdentityAfter",
                                   "actualEnvironmentSha256", "keyNames", "keyNamesSha256",
                                   "nonMetadataEnvironmentSha256", "metadataKeys", "metadataValuesSha256"}
            and execution.get("schema") == "krr-html-worker-runtime-execution-v1",
            "v3 worker runtime execution differs")
    _v3_process_stamp(execution.get("binaryIdentityBefore"), pin, stamp)
    _v3_process_stamp(execution.get("binaryIdentityAfter"), pin, stamp)
    return validate_worker_runtime_environment(
        execution, non_metadata_environment_sha=_text(base_sha, "v3 base environment SHA"),
        metadata_values=values, non_metadata_key_names=cast(list[str], base_names),
        expected_environment_sha=expected_environment_sha,
    )


def _v3_worker_runtime_execution(bundle: Bundle, expected: JsonObject, manifest: JsonObject,
                                 context: JsonObject) -> None:
    seen: set[str] = set()
    actual_environment_sha: str | None = None
    for order in _objects(manifest.get("order"), "v3 pair order"):
        role = _text(order.get("arm"), "v3 worker role")
        require(role in {"baseline", "candidate"}, "v3 worker role differs")
        attempts = _objects(order.get("workerAttempts"), "v3 worker attempts")
        if not attempts:
            require(manifest.get("measurement_status") == "nonComparable" and order.get("status") == "missing",
                    "v3 worker execution evidence is missing")
            continue
        seen.add(role)
        for attempt in attempts:
            lifecycle = _validated_noncomparable_attempt_lifecycle(bundle, attempt)
            exit_code = _integer(attempt.get("actualExit"), "v3 worker exit")
            sample = _integer(attempt.get("sample"), "v3 worker sample")
            _validate_worker_lifecycle_identity(expected, order, lifecycle, sample=sample, exit_code=exit_code)
            actual_environment_sha = validate_v3_worker_runtime_execution(
                expected, context, role, attempt, lifecycle,
                expected_environment_sha=actual_environment_sha,
            )
    require(seen == {"baseline", "candidate"}, "v3 worker role execution evidence missing")
