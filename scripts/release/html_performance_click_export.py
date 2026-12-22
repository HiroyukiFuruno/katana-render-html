"""検証済みの分離前原本からクリックの照合値だけを出力する。"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import html_performance_frozen_reference as frozen
import html_performance_frozen_projection as fixed
import verify_html_performance_evidence as gate
from html_performance_click_identity import CLICK_KINDS, click_digest


def project(bundle: gate.Bundle, reference: gate.JsonObject) -> gate.JsonObject:
    seen: set[str] = set()
    clicks: gate.JsonObject = {}
    for attempt in gate._objects(bundle.manifest["attempts"], "historical attempts"):
        record = bundle.json(attempt["expected"])
        pin = gate._object(record.get("operationPlanRef"), "original plan pin")
        plan = bundle.json(pin)
        name = gate._text(plan["conditionId"], "original condition")
        row = gate._object(reference.get(name), "original comparison row")
        gate.require(name not in seen and row["operationPlanSha256"] == pin["sha256"]
                     == record["operation_plan_sha256"] and row["fixtureSha256"] == plan["fixtureSha256"]
                     and frozen.operation_identity(plan) == row["operationIdentitySha256"],
                     "original operation identity or source differs")
        seen.add(name)
        if plan["operationKind"] not in CLICK_KINDS:
            continue
        evidence = {"path": plan["operationEvidencePath"], "sha256": plan["operationEvidenceSha256"]}
        gate.require(evidence == record["operationEvidenceRef"] == record["domStateRef"],
                     "original operation evidence binding differs")
        clicks[name] = {"planSha256": pin["sha256"], "behaviorSha256": click_digest(plan, bundle.json(evidence))}
    gate.require(len(seen) == 84 and seen == set(reference) and len(clicks) == 18,
                 "original catalog or click inventory differs")
    return {"schema": "krr-html-click-reference-v1", "referenceSha256": fixed.REFERENCE_SHA256,
            "conditions": clicks}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    # 操作原本と現在の測定基準では、同一の操作計画が収録されていることを全件確認する。
    gate.require(gate.sha256(args.bundle / "bundle.json") == frozen._DONOR_MANIFEST,
                 "unverified original operations")
    raw = (root / fixed.REFERENCE_PATH).read_bytes()
    gate.require(hashlib.sha256(raw).hexdigest() == fixed.REFERENCE_SHA256,
                 "fixed reference changed")
    data = project(gate.Bundle(args.bundle), json.loads(raw)["conditions"])
    with args.output.open("x") as out:
        json.dump(data, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
