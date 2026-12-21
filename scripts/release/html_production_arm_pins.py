from __future__ import annotations

from collections.abc import Mapping

import html_performance_reference as reference
import verify_html_performance_evidence as gate
from html_production_build_types import ArmBuildResult
from html_production_pins import FilePin
from html_production_provenance_types import ArmPin


def require_frozen_binary(build: ArmBuildResult) -> None:
    gate.require(not build.binary.is_symlink() and build.binary.resolve() == build.binary
                 and gate.sha256(build.binary) == build.binary_sha256,
                 "frozen build binary changed before measurement")


def expected_arm_pins(builds: Mapping[str, ArmBuildResult], snapshot_sha256: str,
                      build_artifact_refs: Mapping[str, FilePin], *,
                      reference_parent: reference.ReferenceParentProof | None = None,
                      reference_contract: gate.JsonObject | None = None,
                      fresh_snapshot_sha256: str | None = None,
                      fresh_lock_sha256: str | None = None) -> dict[str, ArmPin]:
    gate.require((fresh_snapshot_sha256 is None) == (fresh_lock_sha256 is None),
                 "fresh reference snapshot/lock pins differ")
    arms: dict[str, ArmPin] = {}
    baseline_id = (gate.baseline_arm_id({"referenceParent": reference_contract})
                   if reference_contract is not None else gate.DEFAULT_BASELINE_ARM_ID)
    for arm, build in builds.items():
        require_frozen_binary(build)
        if arm == "baseline" and fresh_lock_sha256 is not None:
            gate.require(build.proof.get("lockSha256") == fresh_lock_sha256,
                         "fresh reference build lock differs")
        source_snapshot = (reference_parent.source_snapshot_sha256
                           if arm == "baseline" and reference_parent is not None else
                           fresh_snapshot_sha256 if arm == "baseline" and fresh_snapshot_sha256 is not None
                           else snapshot_sha256)
        lock_sha = (reference_parent.lock_sha256
                    if arm == "baseline" and reference_parent is not None
                    else fresh_lock_sha256 if arm == "baseline" and fresh_lock_sha256 is not None
                    else gate._text(build.proof.get("lockSha256"), "candidate build lock")
                    if arm == "candidate"
                    else gate.LOCK_SHA)
        gate.digest(lock_sha)
        arms[baseline_id if arm == "baseline" else arm] = {
            "binary_sha256": build.binary_sha256,
            "source_snapshot_sha256": source_snapshot,
            "lock_sha256": lock_sha,
            "build_artifact_ref": build_artifact_refs[arm],
        }
    return arms


def _same_arm_identity(left: Mapping[str, object], right: Mapping[str, object]) -> bool:
    return all(left.get(key) == right.get(key)
               for key in ("binary_sha256", "source_snapshot_sha256", "lock_sha256"))
