from __future__ import annotations

from collections.abc import Mapping

import verify_html_performance_evidence as gate


def _catalog_pair_manifest_fields(plan: Mapping[str, object], condition_id: object,
                                  evidence: object) -> gate.JsonObject:
    condition = gate._text(condition_id, "catalog condition id")
    gate.require(plan.get("conditionId") == condition, "catalog pair condition differs from plan")
    binary_sha = gate._text(plan.get("evidenceBinarySha256"), "catalog evidence binary SHA")
    gate.digest(binary_sha)
    return {"condition_id": condition, "operation_evidence_ref": evidence,
            "binarySha256": binary_sha}
