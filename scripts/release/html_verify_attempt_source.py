from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from html_verify_attempt_model import AttemptRecord
from html_verify_baseline import baseline_arm_id
from html_verify_bundle import Bundle
from html_verify_candidate import _validate_reference_parent_wrapper
from html_verify_contract import source_contract
from html_verify_contract_constants import DEFAULT_BASELINE_ARM_ID, ENDPOINT_FLAGS
from html_verify_contracts import (
    SharedCurrentSource,
    SourceContract,
    SourceEpochV3Validation,
)
from html_verify_endpoints import _v3_origin_and_endpoints, _v3_worker_observations
from html_verify_epoch_contract import _v3_epoch_validation
from html_verify_fields import GitQuery, JsonObject
from html_verify_guard import digest, require, sha256
from html_verify_json_fields import _object, _text
from html_verify_live import fixed_source_pair
from html_verify_numbers import _integer
from html_verify_runtime_identity import _v3_worker_runtime_execution


def authenticate_attempt(
    bundle: Bundle, root: Path, attempt: JsonObject, git_query: GitQuery | None,
    validated_builds: Mapping[str, JsonObject] | None, reuse_context: object,
    remote_context: object, shared_source: SharedCurrentSource | None,
    memory_policy_version: str | None,
) -> tuple[AttemptRecord, SourceContract, Mapping[str, JsonObject] | None]:
    expected = bundle.json(attempt["expected"])
    result = bundle.json(attempt["result"])
    manifest = bundle.json(attempt["pairManifest"])
    source_pair_contract = _object(expected["sourcePair"], "source pair")
    is_v3 = source_pair_contract.get("schema") == "krr-html-performance-source-epoch-v3"
    required_flags = ("measurementExecuted",) if is_v3 else ("measurementExecuted", *ENDPOINT_FLAGS)
    false_flags = [name for name in required_flags if result.get(name) is not True]
    require(not false_flags, f"measurement/endpoint proof absent or false: {', '.join(false_flags)}")
    require(not result.get("failure") and not result.get("endpointFailure"), "failed measurement attempt")
    expected_arms = _object(expected["arms"], "expected arms")
    provenance = _object(expected["provenance"], "expected provenance")
    source_pair = fixed_source_pair(expected)
    recorded_root = root
    if is_v3:
        recorded_root = Path(_text(bundle.json(source_pair["before"])["root"], "fixed source root"))
    if remote_context is not None:
        from html_performance_remote_admission import RemoteEvidenceContext
        require(isinstance(remote_context, RemoteEvidenceContext)
                and remote_context.manifest_sha256 == sha256(bundle.directory / "bundle.json"),
                "remote evidence context differs")
        recorded_root = Path(_text(bundle.json(source_pair["before"])["root"], "recorded source root"))
    expected_baseline = baseline_arm_id(expected)
    require(set(expected_arms) == {expected_baseline, "candidate"}, "versioned baseline/candidate required")
    catalog_expected = expected.get("catalogCondition")
    for key in ("fixture_sha256", "operation_plan_sha256"):
        digest(expected[key])
    if catalog_expected is None:
        digest(expected["expected_dom_state_sha256"])
    for arm_value in expected_arms.values():
        expected_arm = _object(arm_value, "expected arm")
        for key in ("binary_sha256", "source_snapshot_sha256", "lock_sha256"):
            digest(expected_arm[key])
    if validated_builds is not None:
        require(set(validated_builds) == {"baseline", "candidate"}, "validated build arms differ")
        for raw_arm, arm in ((expected_baseline, "baseline"), ("candidate", "candidate")):
            expected_arm = _object(expected_arms[raw_arm], "expected arm")
            build = validated_builds[arm]
            build_ref = _object(expected_arm.get("build_artifact_ref"), "build artifact reference")
            require(bundle.file(build_ref).is_file()
                    and build["binarySha256"] == expected_arm["binary_sha256"]
                    and build["sourceSnapshotSha256"] == expected_arm["source_snapshot_sha256"]
                    and build["lockSha256"] == expected_arm["lock_sha256"],
                    "expected arm differs from validated build artifact")
    digest(provenance["environment_sha256"])
    for tool in ("rustc", "cargo"):
        tool_version = _text(provenance[tool], "tool provenance")
        require(tool_version.startswith(tool + " ") and "\n" in tool_version, "actual tool provenance absent")
    viewport = _object(expected["viewport"], "viewport")
    width, height = (_integer(viewport[key], "viewport dimension") for key in ("width", "height"))
    require(set(viewport) == {"width", "height", "scale"} and type(viewport["scale"]) in (int, float) and viewport["scale"] == 1, "invalid viewport types/scale")
    require(isinstance(expected["operation"], str) and bool(expected["operation"]), "missing operation")
    endpoints = _object(expected["endpointRefs"], "endpoint references")
    before_context, end_context = (bundle.json(endpoints[k]) for k in ("before", "end"))
    epoch_validation: SourceEpochV3Validation | None = None
    if is_v3:
        require(remote_context is None and shared_source is None, "unsupported v3 source context")
        reuse_context, candidate_build = _v3_origin_and_endpoints(
            bundle, root, expected, result, before_context, end_context, git_query=git_query,
        )
        fixed_expected = {**expected, "sourcePair": source_pair,
                          "endpointRefs": {"before": source_pair_contract["epochContextRef"],
                                           "end": source_pair_contract["epochContextRef"]}}
        contract = fixed_expected.get("referenceParent")
        if isinstance(contract, dict) and contract.get("referenceKind") == "fresh-history-source":
            from html_performance_fresh_reference import validate_remote_fresh_reference
            head = _text(bundle.json(source_pair["before"]).get("head"), "fixed source HEAD")
            validated_builds = {
                "baseline": validate_remote_fresh_reference(bundle, root, fixed_expected, head),
                "candidate": candidate_build,
            }
            require(all(validated_builds["baseline"].get(key) == validated_builds["candidate"].get(key)
                        for key in ("cargoExecutableSha256", "rustcExecutableSha256",
                                    "buildEnvironmentSha256", "toolVersions", "cargoConfigPins",
                                    "cargoLauncher", "rustcLauncher", "guardPython")),
                    "v3 fresh reference and candidate build environments differ")
        else:
            require(baseline_arm_id(fixed_expected) != DEFAULT_BASELINE_ARM_ID,
                    "v3 baseline requires an authenticated historical reference")
            validated_builds = {
                "baseline": _validate_reference_parent_wrapper(bundle, root, fixed_expected,
                                                                 git_query=git_query),
                "candidate": candidate_build,
            }
        _v3_worker_observations(bundle, expected, before_context, validated_builds)
        _v3_worker_observations(bundle, expected, end_context, validated_builds)
        _v3_worker_runtime_execution(bundle, expected, manifest, before_context)
        epoch_validation = _v3_epoch_validation(bundle, root, expected, validated_builds,
                                                git_query=git_query,
                                                memory_policy_version=memory_policy_version)
    source = source_contract(bundle, root, expected, git_query=git_query,
                             validated_builds=validated_builds, reuse_context=reuse_context,
                             shared_source=shared_source, epoch_validation=epoch_validation,
                             memory_policy_version=memory_policy_version)
    mapping = {"sourceBeforeEqualsEnd": "source", "inputsBeforeEqualsEnd": "inputs", "registryBeforeEqualsEnd": "registry", "cacheBeforeEqualsEnd": "cache", "cacheUnionBeforeEqualsEnd": "cacheUnion", "cacheUnionScopeRestored": "scope", "configBeforeEqualsEnd": "config", "preferenceBeforeEqualsEnd": "preference", "toolContextBeforeEqualsEnd": "toolContext"}
    if not is_v3:
        require(all(before_context[key] == end_context[key] for key in mapping.values()), "raw endpoint context changed")
        require(before_context["source"] == bundle.json(source_pair["before"]) and end_context["source"] == bundle.json(source_pair["end"]), "source/context endpoint differs")
    require(provenance["environment_sha256"] == _object(endpoints["before"], "before endpoint reference")["sha256"], "measurement context pin differs")
    require(before_context["cacheUnion"] == {"registry": before_context["registry"], "target": before_context["cache"]}, "cache union proof differs")
    for tool in ("rustc", "cargo"):
        require(_object(before_context["toolContext"], "tool context")[tool] == provenance[tool], "measured tool context differs")
    record = AttemptRecord(expected, result, manifest, source_pair, provenance, recorded_root, is_v3, before_context)
    return record, source, validated_builds
