"""Admit the measured candidate arm of the committed pre-split reference."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import html_performance_reference as history
import verify_html_performance_evidence as gate
from verify_html_performance_portable import verify_portable


_DONOR_HEAD = "f818d19af86302ed0790830034f7d007c80aeb4f"
_DONOR_MANIFEST = "84543c2b3b9391024221eca23106fed97fa576d98ff51a2ec8db1cd07907fb82"


@dataclass(frozen=True)
class FrozenCondition:
    catalog_condition: gate.JsonObject
    operation_plan_sha256: str
    operation_identity_sha256: str
    sample_reports: tuple[Path, ...]


def operation_identity(plan: gate.JsonObject) -> str:
    # 実機の操作証跡のパスやバイナリは各試行側で検証し、比較では操作の意味を固定する。
    keys = ("profile", "conditionId", "caseId", "state", "operationKind", "targetSelector",
            "fixtureSha256", "viewport", "operationStream")
    gate.require(plan.get("profile") == "catalog-plan84" and all(key in plan for key in keys),
                 "frozen operation identity is incomplete")
    data = {key: plan[key] for key in keys}
    if plan["operationKind"] in ("input-state-expanded", "input-state-selected"):
        stream = gate._objects(plan["operationStream"], "input-state pointer stream")
        gate.require([operation.get("kind") for operation in stream] == ["pointer_move", "pointer_down", "pointer_up"]
                     and isinstance(plan["targetSelector"], str) and bool(plan["targetSelector"]),
                     "input-state pointer stream is not a single targeted click")
        position = (stream[0].get("x"), stream[0].get("y"))
        gate.require(all(gate._finite_number(value) is not None for value in position)
                     and all((operation.get("x"), operation.get("y")) == position for operation in stream)
                     and all(type(operation.get("button")) is int and operation["button"] == 0 for operation in stream[1:]),
                     "input-state pointer click positions or buttons differ")
        # 対象要素の実測座標は描画に従う。操作種別・対象・ボタンは共通のまま比較する。
        data["operationStream"] = [{key: value for key, value in operation.items() if key not in ("x", "y")}
                                   for operation in stream]
    encoded = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _condition(bundle: gate.Bundle, attempt: gate.JsonObject,
               reference: history.ActiveReference) -> tuple[str, FrozenCondition]:
    expected = bundle.json(attempt["expected"])
    condition = gate._object(expected.get("catalogCondition"), "frozen reference catalog condition")
    identity = gate._text(condition.get("condition_id"), "frozen reference condition ID")
    arm = gate._object(gate._object(expected.get("arms"), "reference arms").get("candidate"),
                       "original reference candidate")
    build_artifact = gate._object(arm.get("build_artifact_ref"), "reference build artifact")
    gate.require(arm.get("binary_sha256") == reference.build_pins["binarySha256"]
                 and arm.get("lock_sha256") == reference.build_pins["lockSha256"]
                 and arm.get("source_snapshot_sha256") == reference.build_pins["sourceSnapshotSha256"]
                 and build_artifact.get("sha256") == reference.build_pins["buildArtifactSha256"],
                 "frozen reference candidate build differs")
    bundle.file(build_artifact)
    return _reports(bundle, attempt, expected, condition, identity, "candidate")


def _reports(bundle: gate.Bundle, attempt: gate.JsonObject, expected: gate.JsonObject,
             condition: gate.JsonObject, identity: str, role: str) -> tuple[str, FrozenCondition]:
    order = gate._objects(bundle.json(attempt["pairManifest"]).get("order"), "reference order")
    pins = gate._objects(expected.get("reportPins"), "reference report pins")
    paths = tuple(bundle.file(pin) for row, pin in zip(order, pins, strict=True)
                  if row.get("arm") == role)
    gate.require(len(paths) == len(set(paths)) == 5, "five frozen reference reports required")
    plan_hash = gate._text(expected.get("operation_plan_sha256"), "frozen operation plan SHA256")
    gate.digest(plan_hash)
    plan_ref = gate._object(expected.get("operationPlanRef"), "frozen operation plan reference")
    gate.require(plan_ref.get("sha256") == plan_hash, "frozen operation plan pin differs")
    return identity, FrozenCondition(condition, plan_hash, operation_identity(bundle.json(plan_ref)), paths)


def _donor_condition(bundle: gate.Bundle, attempt: gate.JsonObject,
                     reference: history.ActiveReference, proof: gate.JsonObject) -> tuple[str, FrozenCondition]:
    expected = bundle.json(attempt["expected"])
    catalog = gate._object(expected.get("catalogCondition"), "frozen donor condition")
    identity = gate._text(catalog.get("condition_id"), "frozen donor condition ID")
    contract = gate._object(expected.get("referenceParent"), "frozen donor reference")
    role = "fresh-history-source-" + reference.record_id
    arm = gate._object(gate._object(expected.get("arms"), "frozen donor arms").get(role), "frozen donor baseline")
    gate.require(gate.baseline_arm_id(expected) == role and contract.get("parentHead") == reference.source_head
                 and contract.get("recordId") == reference.record_id
                 and arm.get("binary_sha256") == proof.get("binarySha256")
                 and arm.get("source_snapshot_sha256") == proof.get("sourceSnapshotSha256")
                 and arm.get("lock_sha256") == proof.get("lockSha256"), "frozen donor reference differs")
    return _reports(bundle, attempt, expected, catalog, identity, "baseline")


def _verified_donor_build(directory: Path, checkout: Path) -> gate.JsonObject:
    # 分離前のロックは分離前の検証器で検査し、KRRのロックに分離後の条件を適用しない。
    gate.require(gate.git(checkout, "rev-parse", "HEAD").strip() == _DONOR_HEAD
                 and not gate.git(checkout, "status", "--porcelain").strip(),
                 "fixed donor controller checkout differs")
    program = """
import json
from pathlib import Path
import sys
sys.path.insert(0, 'scripts/release')
import html_performance_fresh_reference as reference
import verify_html_performance_evidence as gate
directory, head, checksum = sys.argv[1:]
bundle = gate.Bundle(Path(directory))
gate.require(gate.sha256(bundle.directory / 'bundle.json') == checksum, 'donor manifest differs')
first = bundle.json(bundle.manifest['attempts'][0]['expected'])
proof = reference.validate_remote_fresh_reference(bundle, Path.cwd(), first, head)
print(json.dumps({key: proof[key] for key in ('head', 'binarySha256', 'sourceSnapshotSha256', 'lockSha256')}))
"""
    output = subprocess.check_output(
        [sys.executable, "-I", "-B", "-c", program, str(directory.resolve()), _DONOR_HEAD, _DONOR_MANIFEST],
        cwd=checkout, text=True,
    )
    return gate._object(json.loads(output), "fixed donor build proof")


def load_frozen_conditions(directory: Path, root: Path, head: str, *,
                           donor_checkout: Path | None = None) -> dict[str, FrozenCondition]:
    """Validate raw observations against the immutable manifest before exposing reports."""
    reference = history.active_reference_at_commit(root, head, lambda path, args: gate.git(path, *args))
    if reference is None:
        raise ValueError("committed frozen reference is unavailable")
    manifest = directory / "bundle.json"
    manifest_hash = gate.sha256(manifest)
    donor = manifest_hash == _DONOR_MANIFEST
    gate.require(donor or manifest_hash == reference.bundle_manifest_sha256, "untrusted frozen reference manifest")
    verification = verify_portable(directory, manifest_hash)
    if donor:
        gate.require(verification.get("pairedConditions") == 84, "all 84 donor baseline conditions required")
    bundle = gate.Bundle(directory)
    gate.require(bundle.manifest.get("head") == (_DONOR_HEAD if donor else reference.source_head),
                 "frozen reference source commit differs")
    attempts = gate._objects(bundle.manifest.get("attempts"), "frozen reference attempts")
    gate.require(len(attempts) == 84, "all 84 frozen reference attempts required")
    if donor:
        if donor_checkout is None:
            raise ValueError("the frozen donor controller checkout is required")
        proof = _verified_donor_build(directory, donor_checkout)
        gate.require(proof.get("head") == reference.source_head, "frozen donor source differs")
        conditions = dict(_donor_condition(bundle, attempt, reference, proof) for attempt in attempts)
    else:
        conditions = dict(_condition(bundle, attempt, reference) for attempt in attempts)
    gate.require(len(attempts) == len(conditions) == 84, "all 84 frozen reference conditions required")
    gate.require(gate.sha256(manifest) == manifest_hash,
                 "frozen reference manifest changed")
    return conditions
