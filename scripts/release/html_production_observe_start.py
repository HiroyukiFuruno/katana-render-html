from __future__ import annotations

from typing import cast

import html_performance_inventory as inventory_ops
import verify_html_performance_evidence as gate
from html_production_context import context
from html_production_encoding import write
from html_production_pins import FilePin
from html_production_preparation_contract import (
    MeasurementInputs,
    PreparedRun,
    StartContext,
)
from html_production_receipts import _receipt_file_pin
from html_production_resume_validation import _validate_resume_batch


def observe_start(
    setup: PreparedRun, inputs: MeasurementInputs,
) -> StartContext:
    arms = inputs.arms
    binding = setup.baseline.binding
    fixed_epoch = setup.request.fixed_epoch
    git_query = setup.selection.git_query
    head = setup.workspace.head
    initial = setup.snapshot.initial
    input_paths = inputs.input_paths
    lifecycle = setup.selection.lifecycle
    origin_bundle = setup.snapshot.origin_bundle
    output = setup.request.output
    reference_environment = setup.selection.reference_environment
    reference_proof = setup.baseline.reference_proof
    resumed_attempts = setup.selection.resumed_attempts
    resumed_bundle = setup.selection.resumed_bundle
    resumed_receipt = setup.selection.resumed_receipt
    root = setup.request.root
    target = setup.workspace.target
    # 同じ実行内で物理属性が一致する生成物だけ、終点検査で開始時のハッシュを再利用する。
    digest_cache: inventory_ops.DigestCache = {}
    before_context = (context(root, target, input_paths, lifecycle, git_query=git_query,
                              digest_cache=digest_cache)
                      if fixed_epoch is None else
                      context(root, target, input_paths, lifecycle, git_query=git_query,
                              epoch_origin=fixed_epoch, digest_cache=digest_cache))
    if reference_environment is not None:
        from html_performance_frozen_projection import validate_measurement_environment

        validate_measurement_environment(reference_environment, cast(gate.JsonObject, before_context["toolContext"]))
    fixed_context_pin: FilePin | None = None
    program_head: str | None = None
    program_records: gate.SourceRecords = {}
    if fixed_epoch is not None:
        if origin_bundle is None:
            raise ValueError("fixed epoch origin is missing")
        checkout = gate._object(before_context.get("liveCheckout"), "live checkout")
        if resumed_receipt is None:
            program_source = checkout
            fixed_context: gate.JsonObject = {
                "schema": "krr-html-performance-fixed-epoch-context-v1", "source": initial,
                "inputs": before_context["inputs"], "toolContext": before_context["toolContext"],
                "programSource": program_source,
                "measurementCapacityBindingRef": {"path": str(binding.document),
                                                   "sha256": binding.document_sha256},
            }
        else:
            if resumed_bundle is None:
                raise ValueError("resume epoch bundle is missing")
            fixed_context_pin = _receipt_file_pin(resumed_receipt.get("epochContextRef"), "resume epoch context")
            fixed_context = resumed_bundle.json(fixed_context_pin)
            program_source = gate._object(fixed_context.get("programSource"), "resume program source")
            if "measurementCapacityBindingRef" in fixed_context:
                gate.require(fixed_context["measurementCapacityBindingRef"] == {
                    "path": str(binding.document), "sha256": binding.document_sha256,
                }, "resume measurement capacity binding differs")
        program_head = gate._text(program_source.get("head"), "program source HEAD")
        program_records = gate._v3_program_source(root, fixed_context, [dict(before_context)],
                                                  git_query=git_query, memory_policy_version="html-memory-v4")
        from html_performance_source_reuse import _modes
        tree = gate._git_output(root, ("ls-tree", "-r", "-z", program_head), git_query=git_query)
        if not isinstance(tree, bytes):
            raise ValueError("program source Git tree is not binary")
        modes = _modes(tree)
        for name in program_records:
            mode = (root / name).stat().st_mode
            gate.require(modes.get(name) == ("100755" if mode & 0o111 else "100644"),
                         "measurement program mode differs")
        if resumed_receipt is None:
            fixed_context_pin = write(output / "fixed-epoch-context.json", fixed_context)
    before_pin = write(output / "context-before.json", before_context)
    environment_sha = before_pin["sha256"]
    if resumed_receipt is not None and resumed_bundle is not None:
        # 前回の終端と今回の開始が違う場合は、重い測定より先に拒否する。
        _validate_resume_batch(
            resumed_receipt, resumed_bundle, resumed_attempts, head=head, source=initial,
            before_context=before_context, after_context=before_context, arms=arms,
            epoch_root=root if fixed_epoch is not None else None,
            epoch_log_directory=lifecycle if fixed_epoch is not None else None,
            reference_proof=reference_proof,
            git_query=git_query,
        )
    return StartContext(
        digest_cache=digest_cache, before_context=before_context,
        fixed_context_pin=fixed_context_pin, program_records=program_records,
        program_head=program_head, before_pin=before_pin, environment_sha=environment_sha,
    )
