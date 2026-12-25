from __future__ import annotations

import html_performance_transport_scratch as transport_scratch
import verify_html_performance_evidence as gate
from html_production_evidence_contract import (
    AttemptManifest,
    TransportBundle,
    TransportInputs,
)
from html_production_preparation_contract import PlannedBatch
from html_production_transport_files import write_transport_bundle
from html_production_transport_programs import _program_transport_sources


def bundle_evidence(
    batch: PlannedBatch, payload: TransportInputs, records: AttemptManifest,
) -> TransportBundle:
    checkout_sources = payload.checkout_sources
    git_query = batch.setup.selection.git_query
    head = batch.setup.workspace.head
    origin_bundle = batch.setup.snapshot.origin_bundle
    output = batch.setup.request.output
    program_records = batch.opening.program_records
    reference_proof = batch.setup.baseline.reference_proof
    refs = payload.refs
    resumed_bundle = batch.setup.selection.resumed_bundle
    root = batch.setup.request.root
    transport_attempts = records.transport_attempts
    # 生成物だけを輸送し、巨大なCargo targetは公開artifactへ混入させない。
    bundle = output / "bundle"
    with (transport_scratch.transport_workspace(root / "tmp") as staging,
          _program_transport_sources(staging, root, checkout_sources, program_records, refs,
                                     git_query=git_query) as program_sources):
        transport_sources = dict(reference_proof.transport_sources) if reference_proof else {}
        for program_logical, physical in program_sources.items():
            program_prior = transport_sources.setdefault(program_logical, physical)
            gate.require(gate.sha256(program_prior) == gate.sha256(physical), "program transport source collision differs")
        for prior_bundle in (resumed_bundle, origin_bundle):
            if prior_bundle is not None:
                for item in gate._objects(prior_bundle.manifest.get("files"), "previous transport files"):
                    logical_path = gate._text(item.get("originalPath"), "previous transport path")
                    pin = {"path": logical_path, "sha256": gate._text(item.get("sha256"), "previous transport SHA")}
                    physical = prior_bundle.file(pin)
                    if logical_path in transport_sources:
                        gate.require(gate.sha256(transport_sources[logical_path]) == pin["sha256"],
                                     "transport source collision differs")
                    else:
                        transport_sources[logical_path] = physical
        ref_hashes: dict[str, str] = {}
        for ref in refs:
            previous_sha = ref_hashes.setdefault(ref["path"], ref["sha256"])
            gate.require(previous_sha == ref["sha256"], "transport references conflict")
        write_transport_bundle(bundle, head, refs, transport_attempts, source_paths=transport_sources,
                               staging=staging)
    return TransportBundle(
        bundle=bundle,
    )
