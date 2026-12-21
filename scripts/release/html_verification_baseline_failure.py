from __future__ import annotations

from html_verification_context import gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import actual_catalog_operation_kinds


class BaselineFailureTest(MeasurementFixture):
    def test_noncomparable_fragment_allowlist_is_exact_and_parent_bound(self) -> None:
        parent = "reference-parent-371274ed"
        reference_parent = {"role": parent, "referenceKind": "correct-parent-source",
                            "publishedSdk": False, "armId": parent}
        operation_kinds = actual_catalog_operation_kinds()
        self.assertEqual(len(operation_kinds), 84)
        for condition_id, fragment in gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES.items():
            operation_kind = operation_kinds[condition_id]
            expected_operation_kind = (
                "navigation-all-pointer-clicks"
                if condition_id.startswith("navigation/all-toc-links/")
                else "navigation-pointer-click"
            )
            expected = {"referenceParent": reference_parent,
                        "catalogCondition": {"condition_id": condition_id,
                                             "operation_kind": operation_kind}}
            with self.subTest(condition_id=condition_id):
                self.assertEqual(operation_kind, expected_operation_kind)
                self.assertEqual(gate.non_comparable_baseline_fragment(expected), fragment)
        condition_id = next(iter(gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES))
        expected = {"referenceParent": reference_parent,
                    "catalogCondition": {"condition_id": condition_id,
                                         "operation_kind": "navigation"}}
        with self.assertRaisesRegex(ValueError, "reference parent contract identity differs"):
            gate.non_comparable_baseline_fragment({
                **expected, "referenceParent": {**reference_parent, "publishedSdk": True},
            })
        self.assertIsNone(gate.non_comparable_baseline_fragment({
            **expected, "catalogCondition": {**expected["catalogCondition"],
                                             "operation_kind": "static"},
        }))

    def test_noncomparable_fragment_rejects_generic_navigation_kind(self) -> None:
        parent = "reference-parent-371274ed"
        condition_id = next(iter(gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES))
        expected = {
            "referenceParent": {"role": parent, "referenceKind": "correct-parent-source",
                                "publishedSdk": False, "armId": parent},
            "catalogCondition": {"condition_id": condition_id,
                                 "operation_kind": "navigation"},
        }
        self.assertIsNone(gate.non_comparable_baseline_fragment(expected))
