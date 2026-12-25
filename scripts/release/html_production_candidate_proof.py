from __future__ import annotations

import os
import platform
from pathlib import Path

import html_performance_owner_lock
import html_performance_transport_scratch as transport_scratch
import verify_html_performance_evidence as gate
from html_production_build import guarded_arm_build
from html_production_capacity import capacity_transport_refs, load_capacity_binding
from html_production_encoding import write
from html_production_git import _make_git_query
from html_production_pins import FilePin
from html_production_process import _measurement_command
from html_production_source import source, write_build_source_inputs
from html_production_transport_files import write_transport_bundle


def produce_candidate_build_proof(root: Path, output: Path, capacity_document: Path,
                                 capacity_document_sha256: str) -> gate.JsonObject:
    gate.require(platform.system() == "Darwin" and platform.machine() == "arm64",
                 "measurement lane requires macOS Apple Silicon")
    tmp_root = root / "tmp"
    gate.require(not tmp_root.is_symlink() and output.is_relative_to(tmp_root)
                 and not output.exists() and not output.is_symlink(),
                 "fresh ignored owned output required")
    lifecycle = output.parent / f"{output.name}.lifecycle"
    gate.require(not lifecycle.exists() and not lifecycle.is_symlink(),
                 "fresh measurement lifecycle output required")
    owner_lock = html_performance_owner_lock.admit_owner_harness_lock(root)
    os.environ["GIT_OPTIONAL_LOCKS"] = "0"
    git_query = _make_git_query(lifecycle, scratch_root=root / "tmp")
    initial = source(root, git_query=git_query)
    _measurement_command(["just", "runtime-bundle-check"], cwd=root,
                         role="preflight", log_directory=lifecycle)
    gate.require(source(root, git_query=git_query) == initial,
                 "source changed during runtime bundle check")
    binding = load_capacity_binding(root, capacity_document, capacity_document_sha256)
    output.mkdir(parents=True)
    build_inputs = write_build_source_inputs(root, output, initial, binding, git_query=git_query)
    harness = root / gate.HARNESS_ROOT
    gate.require(gate.sha256(harness / "Cargo.lock") == owner_lock[1], "owner harness lock differs")
    build = guarded_arm_build(root, harness, "candidate", binding, build_inputs.source_records,
                              output / "builds" / "candidate", owner_lock=owner_lock)
    build.proof.update({"sourceBeforeRef": build_inputs.source_before,
                        "sourceSnapshotRef": build_inputs.snapshot,
                        "capacityInputRef": build_inputs.capacity_input})
    artifact_pin = write(output / "builds" / "candidate" / "build-artifact.json", build.proof)
    source_end = write(output / "source-end.json", source(root, git_query=git_query))
    gate.require(gate.read_json(Path(source_end["path"])) == initial,
                 "source changed during candidate build")
    refs: list[FilePin] = [build_inputs.source_before, source_end, build_inputs.snapshot,
                           build_inputs.capacity_input, artifact_pin, *build.pins,
                           {"path": str(build.binary), "sha256": build.binary_sha256},
                           *capacity_transport_refs(binding)]
    for log_directory in (lifecycle, *(output / "builds").glob("*.lifecycle")):
        for path in sorted(log_directory.rglob("*")):
            if path.is_file():
                refs.append({"path": str(path), "sha256": gate.sha256(path)})
    bundle = output / "bundle"
    with transport_scratch.transport_workspace(tmp_root) as staging:
        relative_paths = write_transport_bundle(bundle, gate._text(initial["head"], "source HEAD"),
                                                refs, [], staging=staging)
    bundle_sha256 = gate.sha256(bundle / "bundle.json")
    relative_artifact = relative_paths[artifact_pin["path"]]
    facts = gate.validate_candidate_build_proof(
        bundle, root, bundle_sha256, relative_artifact, artifact_pin["sha256"],
        git_query=git_query,
    )
    gate.require(source(root, git_query=git_query) == initial,
                 "source changed during candidate build proof validation")
    relative_binary = relative_paths[str(build.binary)]
    return {
        "schema": "krr-html-candidate-build-proof-result-v1",
        "buildProofValidated": True,
        "htmlPerformanceAcceptance": "not-evaluated",
        "bundleManifest": {"path": str(bundle / "bundle.json"), "sha256": bundle_sha256},
        "candidateBuildArtifact": {"path": str(bundle / relative_artifact),
                                   "sha256": artifact_pin["sha256"]},
        "candidateProbeBinary": {"path": str(bundle / relative_binary),
                                  "sha256": build.binary_sha256},
        "candidateBuildFacts": facts,
    }
