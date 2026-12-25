from __future__ import annotations

from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_build import guarded_arm_build
from html_production_build_types import ArmBuildResult
from html_production_encoding import write
from html_production_pins import FilePin
from html_production_preparation_contract import PreparedRun, VerifiedBuilds
from html_production_receipts import _receipt_file_pin
from html_production_resume_builds import _resume_builds
from html_production_source import source


def prepare_builds(
    setup: PreparedRun,
) -> VerifiedBuilds:
    binding = setup.baseline.binding
    build_inputs = setup.workspace.build_inputs
    fixed_epoch = setup.request.fixed_epoch
    fresh_inputs = setup.workspace.fresh_inputs
    fresh_reference = setup.baseline.fresh_reference
    git_query = setup.selection.git_query
    harness = setup.baseline.harness
    initial = setup.snapshot.initial
    origin_artifact = setup.snapshot.origin_artifact
    origin_bundle = setup.snapshot.origin_bundle
    output = setup.request.output
    owner_lock = setup.baseline.owner_lock
    reference_contract = setup.baseline.reference_contract
    reference_proof = setup.baseline.reference_proof
    reference_wrapper_pin = setup.baseline.reference_wrapper_pin
    resumed_attempts = setup.selection.resumed_attempts
    resumed_bundle = setup.selection.resumed_bundle
    resumed_receipt = setup.selection.resumed_receipt
    root = setup.request.root
    source_records = setup.workspace.source_records
    capacity_configs: list[Path] = []
    binaries: dict[str, Path] = {}
    builds: dict[str, ArmBuildResult] = {}
    build_artifact_refs: dict[str, FilePin] = {}
    build_pins: list[FilePin] = []
    if resumed_bundle is not None and resumed_receipt is not None:
        builds, build_artifact_refs, build_pins = _resume_builds(
            resumed_bundle, resumed_receipt, resumed_attempts, reference_proof=reference_proof,
        )
        binaries = {arm: build.binary for arm, build in builds.items()}
        if reference_wrapper_pin is not None:
            gate.require(build_artifact_refs["baseline"] == reference_wrapper_pin,
                         "resume baseline reference proof differs")
    elif fixed_epoch is not None:
        if origin_bundle is None or origin_artifact is None or reference_proof is None or reference_wrapper_pin is None:
            raise ValueError("fixed epoch requires candidate origin and historical baseline")
        proof = origin_bundle.json(origin_artifact)
        candidate_pin = _receipt_file_pin(proof.get("frozenBinary"), "fixed candidate binary")
        gate.require(candidate_pin == fixed_epoch["workers"].get("candidate")
                     and str(reference_proof.frozen_binary_path)
                     == fixed_epoch["workers"]["baseline"].get("path")
                     and reference_proof.binary_sha256
                     == fixed_epoch["workers"]["baseline"].get("sha256"),
                     "fixed epoch worker roles differ")
        builds = {
            "baseline": ArmBuildResult([], reference_proof.frozen_binary_path,
                                       reference_proof.binary_sha256, {}, []),
            "candidate": ArmBuildResult([], Path(candidate_pin["path"]), candidate_pin["sha256"], proof, []),
        }
        build_artifact_refs = {"baseline": reference_wrapper_pin, "candidate": origin_artifact}
        binaries = {role: build.binary for role, build in builds.items()}
        build_pins = [reference_wrapper_pin, origin_artifact]
    for arm in (() if resumed_receipt is not None or fixed_epoch is not None else ("baseline", "candidate")):
        if arm == "baseline" and reference_proof is not None and reference_wrapper_pin is not None:
            build = ArmBuildResult([], reference_proof.frozen_binary_path,
                                   reference_proof.binary_sha256, {}, [])
        elif arm == "baseline" and fresh_inputs is not None and fresh_reference is not None:
            build = guarded_arm_build(root, fresh_inputs.source_root / gate.HARNESS_ROOT, "candidate",
                                      binding, source_records, output / "builds" / arm,
                                      historical_source=(fresh_inputs.source_root, fresh_reference),
                                      git_query=git_query, owner_lock=owner_lock)
        else:
            build = guarded_arm_build(root, harness, arm, binding, source_records,
                                      output / "builds" / arm,
                                      owner_lock=owner_lock if arm == "candidate" else None)
        capacity_configs = build.configs
        if arm == "baseline" and reference_wrapper_pin is not None:
            build_artifact_pin = reference_wrapper_pin
            build_pins.append(reference_wrapper_pin)
        else:
            if arm == "baseline" and fresh_inputs is not None:
                build.proof.update({"referenceRole": "fresh-history-source",
                                    "controllerSourceBeforeRef": build_inputs.source_before,
                                    "selectedSourceProofRef": fresh_inputs.materialization,
                                    "sourceBeforeRef": fresh_inputs.source_before,
                                    "sourceSnapshotRef": fresh_inputs.snapshot,
                                    "capacityInputRef": build_inputs.capacity_input})
                build_pins.extend([fresh_inputs.materialization, fresh_inputs.source_before,
                                   fresh_inputs.snapshot, build_inputs.source_before])
            else:
                build.proof.update({"sourceBeforeRef": build_inputs.source_before,
                                    "sourceSnapshotRef": build_inputs.snapshot,
                                    "capacityInputRef": build_inputs.capacity_input})
            build_artifact_pin = write(output / "builds" / arm / "build-artifact.json", build.proof)
        build_artifact_refs[arm] = build_artifact_pin
        if arm != "baseline" or reference_wrapper_pin is None:
            build_pins.extend([*build.pins, build_artifact_pin])
        binaries[arm] = build.binary
        builds[arm] = build
        gate.require(source(root, git_query=git_query) == initial, "source changed during build")
    if fresh_inputs is not None:
        baseline_proof, candidate_proof = builds["baseline"].proof, builds["candidate"].proof
        gate.require(all(baseline_proof.get(key) == candidate_proof.get(key) for key in (
            "cargoLauncher", "rustcLauncher", "cargoExecutable", "rustcExecutable",
            "toolVersions", "buildEnvironmentSha256", "cargoConfigPins", "guardPython")),
            "fresh reference and candidate build environments differ")
        if reference_contract is None:
            raise ValueError("fresh reference contract is missing")
        reference_contract["sourceRefs"] = [baseline_proof[key] for key in (
            "controllerSourceBeforeRef", "selectedSourceProofRef", "sourceBeforeRef", "sourceSnapshotRef")]
    return VerifiedBuilds(
        capacity_configs=capacity_configs, binaries=binaries, builds=builds,
        build_artifact_refs=build_artifact_refs, build_pins=build_pins,
    )
