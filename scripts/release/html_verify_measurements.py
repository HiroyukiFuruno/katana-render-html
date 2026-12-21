"""計測結果から対象条件・使用したビルド・報告値の整合性を確認する。"""
from __future__ import annotations

from pathlib import Path

from html_verify_acceptance import _catalog_memory_summary, _require_catalog_attempt_set
from html_verify_attempt import validate_attempt
from html_verify_builds import _same_binary_v3_reuse_context, validate_expected_builds
from html_verify_bundle import Bundle
from html_verify_catalog_summary import catalog_result
from html_verify_contract_constants import VIEWPORTS
from html_verify_contracts import SharedCurrentSource, _memory_policy_kwargs
from html_verify_current import _verified_reuse_context, current_source
from html_verify_epoch import PartialEpochCurrentBuild
from html_verify_fields import GitQuery, JsonObject
from html_verify_git import git
from html_verify_guard import require, sha256
from html_verify_json_fields import _object, _objects, _text
from html_verify_live import fixed_source_pair
from html_verify_policy import PHASES
from html_verify_reuse import _host_load_source_records, _verified_v3_reuse_context


def _verify_impl(directory: Path, root: Path, *, git_query: GitQuery | None = None,
            require_catalog: bool, diagnostic_catalog: bool = False,
                         reuse_context: object = None, remote_context: object = None,
                         memory_policy_version: str | None = None,
                         current_build: PartialEpochCurrentBuild | None = None) -> JsonObject:
    bundle = Bundle(directory)
    head = git(root, "rev-parse", "HEAD", git_query=git_query).strip()
    attempts = _objects(bundle.manifest["attempts"], "viewport attempts")
    first_expected = bundle.json(attempts[0]["expected"]) if attempts else {}
    first_pair_value = first_expected.get("sourcePair")
    first_pair = _object(first_pair_value, "source pair") if first_pair_value is not None else {}
    first_is_v3 = first_pair.get("schema") == "krr-html-performance-source-epoch-v3"
    if remote_context is not None:
        from html_performance_remote_admission import RemoteEvidenceContext
        require(isinstance(remote_context, RemoteEvidenceContext)
                and reuse_context is None and not diagnostic_catalog
                and remote_context.head == head
                and remote_context.manifest_sha256 == sha256(directory / "bundle.json"),
                "remote evidence context differs")
    if current_build is not None:
        require(reuse_context is not None and first_is_v3 and bool(attempts),
                "current build reuse requires v3 source context")
    if reuse_context is None:
        require(bundle.manifest["head"] == head, "bundle is not current HEAD")
    else:
        from html_performance_source_reuse import SourceReuseContext
        if not isinstance(reuse_context, SourceReuseContext):
            raise ValueError("invalid source reuse context")
        checked_context = (_same_binary_v3_reuse_context(
            bundle, root, first_expected, bundle.json(attempts[0]["result"]), current_build,
            git_query=git_query, memory_policy_version=memory_policy_version)
            if current_build is not None else _verified_v3_reuse_context(
            bundle, root, reuse_context.measured_head, first_expected, git_query=git_query,
            memory_policy_version=memory_policy_version)
            if first_is_v3 else _verified_reuse_context(
                root, reuse_context.measured_head, git_query=git_query,
                allow_test_changes=reuse_context.artifact_equivalence,
                **_memory_policy_kwargs(memory_policy_version)))
        require(bundle.manifest["head"] == reuse_context.measured_head
                and head == reuse_context.eligible_head
                and checked_context == reuse_context, "reuse HEAD or source differs")
        head = reuse_context.measured_head
    if require_catalog:
        _require_catalog_attempt_set(attempts, first_expected)
    if "catalogCondition" in first_expected:
        require(len(attempts) == 84, "catalog performance requires all 84 conditions")
        expected_rows = [bundle.json(attempt["expected"]) for attempt in attempts]
        v3_rows = [_object(value.get("sourcePair"), "source pair").get("schema")
                   == "krr-html-performance-source-epoch-v3" for value in expected_rows]
        if any(v3_rows):
            require(remote_context is None, "unsupported v3 remote source context")
            require(diagnostic_catalog or reuse_context is not None,
                    "v3 formal acceptance requires current build equivalence")
            require(all(value.get("arms") == first_expected.get("arms")
                        and fixed_source_pair(value) == fixed_source_pair(first_expected)
                        for value in expected_rows),
                    "v3 catalog attempts do not share the fixed build and source")
            require(first_is_v3 and all(
                _object(value.get("sourcePair"), "source pair").get("epochContextRef")
                == first_pair.get("epochContextRef") for value in expected_rows),
                "v3 catalog program source differs")
        legacy_expected = next((value for value, is_v3 in zip(expected_rows, v3_rows, strict=True)
                                if not is_v3), None)
        validated_builds: dict[str, JsonObject] | None = None
        if not diagnostic_catalog:
            if remote_context is None:
                if legacy_expected is not None:
                    validated_builds = validate_expected_builds(
                        bundle, root, legacy_expected, git_query=git_query, reuse_context=reuse_context)
            else:
                assert isinstance(remote_context, RemoteEvidenceContext)
                validated_builds = remote_context.builds
        shared_source: SharedCurrentSource | None = None
        shared_before: JsonObject | None = None
        if remote_context is None and reuse_context is None and legacy_expected is not None:
            source_pair = fixed_source_pair(legacy_expected)
            shared_before = bundle.json(source_pair["before"])
            shared_source = SharedCurrentSource(root, _text(shared_before.get("head"), "source HEAD"),
                                                current_source(root, shared_before, git_query=git_query),
                                                Path(_text(shared_before.get("root"), "source root")))
        assessments: list[JsonObject] | None = [] if memory_policy_version is not None else None
        exceptions: list[JsonObject] | None = [] if memory_policy_version is not None else None
        fixed_rows: JsonObject | None = None
        if first_expected.get("fixedReferenceRef") is not None:
            from html_performance_frozen_projection import load_committed_reference

            fixed_pin = _object(first_expected["fixedReferenceRef"], "fixed reference pin")
            require(all(value.get("fixedReferenceRef") == fixed_pin for value in expected_rows),
                    "catalog attempts do not share the fixed reference")
            fixed_rows = load_committed_reference(root, head, transported=bundle.file(fixed_pin), git_query=git_query)
        if remote_context is None:
            values = [validate_attempt(bundle, root, attempt, git_query=git_query,
                                       validated_builds=None if is_v3 else validated_builds,
                                       reuse_context=reuse_context,
                                       shared_source=None if is_v3 else shared_source,
                                       memory_policy_version=memory_policy_version,
                                       memory_assessment_sink=assessments,
                                       memory_exception_sink=exceptions, fixed_reference_rows=fixed_rows)
                      for attempt, is_v3 in zip(attempts, v3_rows, strict=True)]
        else:
            values = [validate_attempt(bundle, root, attempt, git_query=git_query,
                                       validated_builds=validated_builds, reuse_context=reuse_context,
                                       remote_context=remote_context,
                                       memory_policy_version=memory_policy_version,
                                       memory_assessment_sink=assessments,
                                       memory_exception_sink=exceptions, fixed_reference_rows=fixed_rows)
                      for attempt in attempts]
        if fixed_rows is None:
            memory_summary = _catalog_memory_summary(bundle, attempts, assessments=assessments)
        else:
            from html_performance_fixed_memory import POLICY_VERSION

            memory_summary = {"memoryPolicyVersion": POLICY_VERSION, "retainedMemoryConditions": 84,
                              "fixedReferenceConditions": 84}
        if exceptions:
            memory_summary["memoryPolicyExceptions"] = exceptions
        from html_performance_host_load_validation import verify_catalog_host_load
        verify_catalog_host_load(bundle, attempts, _host_load_source_records(
            bundle, root, first_expected, head, git_query=git_query,
            memory_policy_version=memory_policy_version))
        return catalog_result(
            bundle, root, git_query, head, values, fixed_rows, exceptions, memory_summary,
            first_expected, remote_context, diagnostic_catalog, shared_source, shared_before,
        )
    require(len(attempts) == 3, "all three viewports required")
    values = [validate_attempt(bundle, root, attempt, git_query=git_query) for attempt in attempts]
    require([v["viewport"] for v in values] == [{"width": w, "height": h, "scale": 1} for w, h in VIEWPORTS], "viewport coverage/order differs")
    shared = [{k: v[k] for k in v if k != "viewport"} for v in values]
    require(shared[0] == shared[1] == shared[2], "three viewports do not share exact source/fixture/state/build/context")
    return {"head": head, "checks": 60, "phaseRecords": len(VIEWPORTS) * len(PHASES) * 50, "performanceNonregression": True}
