"""クリック位置を含む実測を検証し、比較に使う操作と結果を取り出す。"""

from __future__ import annotations

import hashlib
import json

import html_performance_frozen_reference as frozen
import verify_html_performance_evidence as gate

CLICK_KINDS = frozenset({
    "script-real-events", "input-state-filled-save",
    "navigation-pointer-click", "navigation-all-pointer-clicks",
})
_POINTERS = {"pointer_move", "pointer_down", "pointer_up"}


def _without_position(operation: gate.JsonObject) -> gate.JsonObject:
    if operation.get("kind") not in _POINTERS:
        return operation
    return {k: v for k, v in operation.items() if k not in {"x", "y"}}


def _step(step: gate.JsonObject) -> gate.JsonObject:
    # 移動・押下・解放の座標自体は、実機の記録から再構成した操作列と別途照合する。
    if step.get("kind") in {"move", "down", "up"}:
        return {"kind": step["kind"], "targetNodeId": step["targetNodeId"]}
    return step


def _navigation(evidence: gate.JsonObject) -> object:
    if evidence["kind"] == "navigation-pointer-click":
        return {k: evidence[k] for k in ("hashBefore", "hashAfter", "destination", "destinationTarget")}
    if evidence["kind"] == "navigation-all-pointer-clicks":
        fields = ("destination", "hashBefore", "hashAfter", "targetVisible", "scrollY")
        return [{k: link[k] for k in fields} for link in gate._objects(evidence.get("links"), "links")]
    return None


def click_digest(plan: gate.JsonObject, report: gate.JsonObject) -> str:
    kind = gate._text(plan.get("operationKind"), "click operation kind")
    gate.require(kind in CLICK_KINDS, "unapproved click operation")
    evidence = gate._object(report.get("operationEvidence"), "observed click")
    # Rustの実測では倍率1.0、計画は1。真偽値や寸法の違いは受け入れない。
    planned = gate._object(plan.get("viewport"), "planned viewport")
    viewport = gate._object(report.get("viewport"), "observed viewport")
    gate.require(set(planned) == set(viewport) == {"width", "height", "scale"}
                 and all(gate._integer(viewport[k], k) == gate._integer(planned[k], k) for k in ("width", "height"))
                 and gate._numeric(viewport["scale"], "scale") == gate._numeric(planned["scale"], "scale") == 1,
                 "click viewport differs")
    fields = {"conditionId": "conditionId", "caseId": "caseId", "boundaryState": "state",
              "operationKind": "operationKind", "htmlSha256": "fixtureSha256",
              "binarySha256": "evidenceBinarySha256"}
    gate.require(all(k in report and v in plan and gate._same_json(report[k], plan[v])
                     for k, v in fields.items()), "click report binding differs")
    gate.require(report.get("status") == evidence.get("status") == "observed"
                 and evidence.get("schema") == "krr-html84-operation-evidence-v1"
                 and evidence.get("kind") == kind and "state" in report
                 and evidence.get("sourceSha256Before") == evidence.get("sourceSha256After")
                 == plan["fixtureSha256"], "click evidence source or status differs")
    # 入力HTMLに対する期待値は既存producer/validatorが照合する。
    # ここでは観測の自己整合に加え、過去の全イベント・結果との一致も要求する。
    result = report["state"]
    stream = gate.catalog_operation_stream(kind, evidence, result, result)
    gate.require(gate._same_json(stream, plan.get("operationStream")), "observed click stream differs")
    for op in stream:
        if op.get("kind") in _POINTERS:
            gate.require(0 <= gate._numeric(op.get("x"), "click x") < gate._integer(viewport["width"], "width")
                         and 0 <= gate._numeric(op.get("y"), "click y") < gate._integer(viewport["height"], "height"),
                         "click outside viewport")
    normalized = {**plan, "operationStream": [_without_position(op) for op in stream]}
    post = gate._object(evidence.get("postFrame"), "click post frame")
    data = {
        "operation": frozen.operation_identity(normalized),
        "target": evidence["target"],
        "steps": [_step(s) for s in gate._objects(evidence.get("steps"), "click steps")],
        "delivery": evidence["delivery"],
        "state": evidence["state"], "result": result,
        "events": evidence.get("events"), "navigation": _navigation(evidence),
        "postFrame": {k: post[k] for k in ("contentHeight", "scrollY")},
    }
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()
