from __future__ import annotations

from typing import cast

import html_performance_remote_evidence as remote_evidence
import verify_html_performance_evidence as gate
from html_production_catalog_capture import _validate_catalog_capture_envelope
from html_production_inventory import _live_checkout
from html_production_pins import FilePin
from html_production_process import _measurement_command
from html_production_run_contract import (
    BatchSelection,
    ProductionRequest,
    SourceSnapshot,
)
from html_production_source import source


def validate_sources(
    request: ProductionRequest, selection: BatchSelection,
) -> SourceSnapshot:
    _allow_catalog_diagnostic = request._allow_catalog_diagnostic
    catalog_binary_refs = selection.catalog_binary_refs
    catalog_conditions = selection.catalog_conditions
    catalog_manifest_pin = selection.catalog_manifest_pin
    catalog_plan_pin = selection.catalog_plan_pin
    fixed_epoch = request.fixed_epoch
    git_query = selection.git_query
    lifecycle = selection.lifecycle
    resumed_bundle = selection.resumed_bundle
    resumed_receipt = selection.resumed_receipt
    root = request.root
    # 生成済みJSとsourceの同期が未確認のcandidateをビルド・計測しない。
    origin_bundle: gate.Bundle | None = None
    origin_artifact: FilePin | None = None
    fixed_source_end: FilePin | None = None
    if fixed_epoch is not None:
        remote_evidence.validate_fixed_epoch_candidate_origin(
            fixed_epoch["directory"], root, fixed_epoch["manifest_sha256"],
            fixed_epoch["artifact_path"], fixed_epoch["artifact_sha256"], fixed_epoch["head"],
            git_query=git_query,
        )
        origin_bundle = gate.Bundle(fixed_epoch["directory"])
        origin_artifact = cast(FilePin, origin_bundle.relative_reference(
            fixed_epoch["artifact_path"], fixed_epoch["artifact_sha256"]))
    if fixed_epoch is None:
        initial = source(root, git_query=git_query)
        initial_live: gate.JsonObject | None = None
    else:
        if origin_bundle is None or origin_artifact is None:
            raise ValueError("fixed epoch origin is missing")
        origin_proof = origin_bundle.json(origin_artifact)
        initial = origin_bundle.json(origin_proof["sourceBeforeRef"])
        if resumed_receipt is None:
            source_ends = [
                {"path": gate._text(item.get("originalPath"), "origin source end path"),
                 "sha256": gate._text(item.get("sha256"), "origin source end SHA")}
                for item in gate._objects(origin_bundle.manifest.get("files"), "origin files")
                if gate._text(item.get("originalPath"), "origin path").endswith("/source-end.json")
            ]
            gate.require(len(source_ends) == 1, "fixed epoch source end is missing or ambiguous")
            fixed_source_end = cast(FilePin, source_ends[0])
            end_source = origin_bundle.json(fixed_source_end)
            gate.require(all(initial.get(key) == end_source.get(key) for key in gate.SOURCE_KEYS)
                         and end_source.get("stableEndpoints") is True,
                         "fixed epoch original source endpoints differ")
        initial_live = _live_checkout(root, lifecycle)
        if resumed_receipt is not None and resumed_bundle is not None:
            epoch_context = gate._object(resumed_receipt.get("epochContextRef"), "resume epoch context")
            resumed_program_context = resumed_bundle.json(epoch_context)
            gate._v3_program_source(root, resumed_program_context, [{"liveCheckout": initial_live}],
                                    git_query=git_query, memory_policy_version="html-memory-v4")
    def require_source_stable(message: str) -> None:
        if fixed_epoch is None:
            gate.require(source(root, git_query=git_query) == initial, message)
        else:
            gate.require(_live_checkout(root, lifecycle) == initial_live, message)
    catalog_capture_validation: gate.JsonObject | None = None
    if catalog_conditions is not None:
        if (catalog_manifest_pin is None or catalog_plan_pin is None
                or catalog_binary_refs is None):
            raise ValueError("catalog capture validation pins are missing")
        validation = _measurement_command(
            ["bun", "run", "scripts/html/fidelity-acceptance-cli.ts",
             "catalog-stage90-validate-captures", catalog_manifest_pin["path"],
             catalog_plan_pin["path"]],
            cwd=root, role="preflight", log_directory=lifecycle,
        )
        catalog_capture_validation = _validate_catalog_capture_envelope(
            validation.stdout, catalog_manifest_pin, catalog_plan_pin, catalog_conditions,
        )
        gate._require_html84_acceptance(
            catalog_capture_validation, diagnostic=_allow_catalog_diagnostic,
        )
        require_source_stable("source changed during strict Chrome capture validation")
    return SourceSnapshot(
        origin_bundle=origin_bundle, origin_artifact=origin_artifact,
        fixed_source_end=fixed_source_end, initial=initial,
        require_source_stable=require_source_stable,
        catalog_capture_validation=catalog_capture_validation,
    )
