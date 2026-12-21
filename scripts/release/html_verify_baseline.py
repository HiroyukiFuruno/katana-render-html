from __future__ import annotations

from collections.abc import Mapping

from html_verify_contract_constants import (
    DEFAULT_BASELINE_ARM_ID,
    NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES,
    REFERENCE_PARENT_ARM_ID,
)
from html_verify_guard import require
from html_verify_json_fields import _object, _text


def baseline_arm_id(expected: Mapping[str, object]) -> str:
    """期待値が選択する比較基準armを返す。旧証跡は既定で不変にする。"""
    reference = expected.get("referenceParent")
    if reference is None:
        return DEFAULT_BASELINE_ARM_ID
    value = _object(reference, "reference parent contract")
    role = value.get("role")
    legacy = role == REFERENCE_PARENT_ARM_ID and value.get("referenceKind") == "correct-parent-source"
    record_id = value.get("recordId")
    historical = (isinstance(record_id, str) and bool(record_id)
                  and role == "reference-history-" + record_id
                  and value.get("referenceKind") == "accepted-history-candidate"
                  and value.get("originalArm") == "candidate")
    fresh = (isinstance(record_id, str) and bool(record_id)
             and role == "fresh-history-source-" + record_id
             and value.get("referenceKind") == "fresh-history-source"
             and value.get("originalArm") == "candidate")
    require((legacy or historical or fresh) and value.get("publishedSdk") is False,
            "reference parent contract identity differs")
    arm_id = _text(value.get("armId"), "reference parent arm id")
    require(arm_id == role, "reference parent arm id differs")
    return arm_id


def non_comparable_baseline_fragment(expected: Mapping[str, object]) -> str | None:
    """既知の旧parent fragment拒否だけを比較不能候補として識別する。"""
    if baseline_arm_id(expected) != REFERENCE_PARENT_ARM_ID:
        return None
    catalog = expected.get("catalogCondition")
    if not isinstance(catalog, dict):
        return None
    condition_id = catalog.get("condition_id")
    if not isinstance(condition_id, str):
        return None
    expected_operation_kind = (
        "navigation-all-pointer-clicks"
        if condition_id.startswith("navigation/all-toc-links/")
        else "navigation-pointer-click"
    )
    if catalog.get("operation_kind") != expected_operation_kind:
        return None
    return NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES.get(condition_id)
