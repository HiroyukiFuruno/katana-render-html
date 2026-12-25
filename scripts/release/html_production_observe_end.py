from __future__ import annotations

from collections.abc import Mapping
from typing import cast

import verify_html_performance_evidence as gate
from html_production_context import context
from html_production_encoding import write
from html_production_evidence_contract import EndContext
from html_production_preparation_contract import PlannedBatch
from html_production_provenance_types import ContextSnapshot
from html_production_receipts import _receipt_file_pin
from html_production_resume_validation import _validate_resume_batch


def observe_end(
    batch: PlannedBatch,
) -> EndContext:
    arms = batch.inputs.arms
    before_context = batch.opening.before_context
    build_inputs = batch.setup.workspace.build_inputs
    digest_cache = batch.opening.digest_cache
    fixed_context_pin = batch.opening.fixed_context_pin
    fixed_epoch = batch.setup.request.fixed_epoch
    fixed_source_end = batch.setup.snapshot.fixed_source_end
    git_query = batch.setup.selection.git_query
    head = batch.setup.workspace.head
    initial = batch.setup.snapshot.initial
    input_paths = batch.inputs.input_paths
    inventory_digest = batch.setup.workspace.inventory_digest
    lifecycle = batch.setup.selection.lifecycle
    origin_artifact = batch.setup.snapshot.origin_artifact
    origin_bundle = batch.setup.snapshot.origin_bundle
    output = batch.setup.request.output
    reference_proof = batch.setup.baseline.reference_proof
    resumed_attempts = batch.setup.selection.resumed_attempts
    resumed_bundle = batch.setup.selection.resumed_bundle
    resumed_receipt = batch.setup.selection.resumed_receipt
    root = batch.setup.request.root
    target = batch.setup.workspace.target
    fixed_pair: gate.JsonObject | None = None
    after_context = (context(root, target, input_paths, lifecycle, git_query=git_query,
                             digest_cache=digest_cache)
                     if fixed_epoch is None else
                     context(root, target, input_paths, lifecycle, git_query=git_query,
                             epoch_origin=fixed_epoch, digest_cache=digest_cache))
    if resumed_receipt is not None and resumed_bundle is not None:
        _validate_resume_batch(
            resumed_receipt, resumed_bundle, resumed_attempts, head=head, source=initial,
            before_context=before_context, after_context=after_context, arms=arms,
            epoch_root=root if fixed_epoch is not None else None,
            epoch_log_directory=lifecycle if fixed_epoch is not None else None,
            reference_proof=reference_proof,
            git_query=git_query,
        )
    end_pin = write(output / "context-end.json", after_context)
    if fixed_epoch is None:
        source_end = write(output / "source-end.json", cast(ContextSnapshot, after_context)["source"])
    elif resumed_bundle is not None and resumed_receipt is not None:
        source_end = _receipt_file_pin(gate._object(resumed_receipt["source"], "resume source")["end"],
                                       "fixed epoch source end")
        if resumed_attempts:
            previous_expected = resumed_bundle.json(resumed_attempts[0]["expected"])
            previous_pair = gate._object(previous_expected["sourcePair"], "resumed source pair")
            gate.require(previous_pair.get("schema") == "krr-html-performance-source-epoch-v3"
                         and previous_pair.get("epochContextRef") == fixed_context_pin,
                         "fixed epoch cannot reuse legacy or mismatched attempts")
            fixed_pair = gate._object(previous_pair["epochSourcePair"], "fixed epoch source pair")
            gate.require(fixed_pair.get("end") == source_end, "fixed epoch source end differs")
        else:
            if origin_bundle is None or origin_artifact is None:
                raise ValueError("fixed epoch origin is missing")
            origin_proof = origin_bundle.json(origin_artifact)
            original_capacity = _receipt_file_pin(origin_proof.get("capacityInputRef"), "fixed capacity input")
            fixed_pair = {"before": build_inputs.source_before, "end": source_end,
                          "approvedSourceRef": build_inputs.source_before,
                          "inputPins": [build_inputs.source_before, original_capacity],
                          "approvedInventoryDigest": inventory_digest, "snapshot": build_inputs.snapshot}
    else:
        if fixed_source_end is None:
            raise ValueError("fixed epoch source end is missing")
        source_end = fixed_source_end
        fixed_pair = {"before": build_inputs.source_before, "end": source_end,
                      "approvedSourceRef": build_inputs.source_before,
                      "inputPins": [build_inputs.source_before, build_inputs.capacity_input],
                      "approvedInventoryDigest": inventory_digest, "snapshot": build_inputs.snapshot}
    mapping = {"sourceBeforeEqualsEnd": "source", "inputsBeforeEqualsEnd": "inputs", "registryBeforeEqualsEnd": "registry", "cacheBeforeEqualsEnd": "cache", "cacheUnionBeforeEqualsEnd": "cacheUnion", "cacheUnionScopeRestored": "scope", "configBeforeEqualsEnd": "config", "preferenceBeforeEqualsEnd": "preference", "toolContextBeforeEqualsEnd": "toolContext"}
    if fixed_epoch is not None:
        mapping["sourceBeforeEqualsEnd"] = "liveCheckout"
    before_endpoint: Mapping[str, object] = before_context
    after_endpoint: Mapping[str, object] = after_context
    flags = {name: before_endpoint[key] == after_endpoint[key] for name, key in mapping.items()}
    return EndContext(
        after_context=after_context, end_pin=end_pin, source_end=source_end, fixed_pair=fixed_pair,
        flags=flags,
    )
