from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

import html_performance_host_load_validation as load_validation
import html_performance_memory_policy as memory_policy
import verify_html_performance_evidence as gate
from html_production_encoding import encoded
from html_production_failed_receipt import (
    _finalize_with_failure_receipt,
    _seal_failed_batch,
)
from html_production_pins import FilePin
from html_production_provenance_types import FixedEpochContextInput
from html_production_receipts import _attempt_condition_id


def _verify_completed_host_load(
    bundle: gate.Bundle, root: Path, attempts: Sequence[Mapping[str, FilePin]], *,
    git_query: gate.GitQuery | None,
) -> None:
    if attempts:
        head = gate._text(bundle.manifest.get("head"), "bundle head")
        first_expected = bundle.json(attempts[0]["expected"])
        source_pair = gate._object(first_expected.get("sourcePair"), "attempt source pair")
        if source_pair.get("schema") == "krr-html-performance-source-epoch-v3":
            fixed_context = bundle.json(source_pair["epochContextRef"])
            program_source = gate._object(fixed_context.get("programSource"), "program source")
            head = gate._text(program_source.get("head"), "program source HEAD")
        records = gate.committed_records(root, head, git_query=git_query)
        rows: list[gate.JsonObject] = [{key: value for key, value in attempt.items()}
                                       for attempt in attempts]
        load_validation.verify_catalog_host_load(bundle, rows, records)


def _verify_and_seal_catalog_batch(
    bundle: Path,
    root: Path,
    attempts: Sequence[Mapping[str, FilePin]],
    complete_ids: Sequence[str],
    *,
    formal_ready: bool,
    diagnostic: bool,
    batch_failure: BaseException | None,
    seal: Callable[[], FilePin],
    summary: gate.JsonObject,
    git_query: gate.GitQuery | None,
    epoch_origin: FixedEpochContextInput | None = None,
    failure_seal: Callable[[], FilePin] | None = None,
) -> gate.JsonObject | None:
    seal_started = False

    def tracked_seal() -> FilePin:
        nonlocal seal_started
        seal_started = True
        return seal()

    def finalize() -> gate.JsonObject | None:
        gate.require(epoch_origin is None or not formal_ready,
                     "fixed epoch requires final current-build verification")
        if batch_failure is None and formal_ready:
            verified = (gate._verify_catalog_diagnostic(bundle, root, git_query=git_query) if diagnostic else
                        gate.verify(bundle, root, git_query=git_query,
                                    memory_policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION))
            tracked_seal()
            return verified

        current_bundle = gate.Bundle(bundle)
        validated_builds: Mapping[str, gate.JsonObject] | None = None
        shared_source: gate.SharedCurrentSource | None = None
        shared_before: gate.JsonObject | None = None
        if attempts and not diagnostic and epoch_origin is None:
            first_expected = current_bundle.json(attempts[0]["expected"])
            validated_builds = gate.validate_expected_builds(
                current_bundle, root, first_expected, git_query=git_query,
            )
            if complete_ids:
                shared_before = current_bundle.json(gate.fixed_source_pair(first_expected)["before"])
                shared_source = gate.SharedCurrentSource(
                    root, gate._text(shared_before.get("head"), "source HEAD"),
                    gate.current_source(root, shared_before, git_query=git_query),
                    Path(gate._text(shared_before.get("root"), "source root")),
                )
        complete = set(complete_ids)
        completed_attempts = []
        for attempt in attempts:
            if _attempt_condition_id(current_bundle, attempt) in complete:
                if epoch_origin is not None:
                    expected = current_bundle.json(attempt["expected"])
                    gate.require(gate._object(expected.get("sourcePair"), "epoch source pair").get("schema")
                                 == "krr-html-performance-source-epoch-v3", "legacy epoch attempt cannot be sealed")
                gate.validate_attempt(
                    current_bundle, root, dict(attempt), git_query=git_query,
                    validated_builds=validated_builds,
                    shared_source=shared_source,
                    memory_policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION,
                )
                completed_attempts.append(attempt)
        _verify_completed_host_load(current_bundle, root, completed_attempts, git_query=git_query)
        if shared_source is not None and shared_before is not None:
            gate.require(gate.current_source(root, shared_before, git_query=git_query) == shared_source.records,
                         "source changed during batch validation")
        if batch_failure is not None:
            _seal_failed_batch(batch_failure, tracked_seal, summary)
        tracked_seal()
        return None

    def seal_failure_if_needed() -> None:
        if not seal_started and failure_seal is not None:
            failure_seal()

    return _finalize_with_failure_receipt(finalize, seal_failure_if_needed)


def write_formal_verification_receipt(bundle: Path, head: str, result: gate.JsonObject) -> None:
    gate.require(result.get("head") == head and result.get("conditions") == 84
                 and result.get("candidateConditions") == 84,
                 "formal verifier must establish all 84 candidate conditions")
    gate._require_formal_release_result(result)
    receipt = {"schema": "krr-html-performance-producer-verification-v1",
               "role": "producer-formal-verification", "head": head,
               "bundleManifestSha256": gate.sha256(bundle / "bundle.json"), "result": result}
    with (bundle / "producer-verification.json").open("xb") as stream:
        stream.write(encoded(receipt))
