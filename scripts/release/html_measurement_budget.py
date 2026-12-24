from __future__ import annotations

import os
from unittest.mock import patch

import html_production_budget as production_budget
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class BudgetTest(BatchFixture):
    def test_condition_deadline_extends_only_new_full_local_measurements(self) -> None:
        initial = 3600.0
        for completed, expected in ((0, initial), (27, initial), (28, initial + 25.0),
                                    (83, initial + 1400.0), (84, initial + 1425.0)):
            with self.subTest(completed=completed):
                self.assertEqual(
                    production_budget.condition_deadline(initial, completed=completed, full_local=True),
                    expected,
                )
        self.assertIsNone(
            production_budget.condition_deadline(None, completed=84, full_local=True)
        )
        self.assertEqual(
            production_budget.condition_deadline(initial, completed=84, full_local=False),
            initial,
        )
        deadline = production_budget.condition_deadline(initial, completed=84, full_local=True)
        with (patch.object(production_budget.time, "monotonic", return_value=deadline),
              self.assertRaises(production_budget.BatchBudgetExhausted)):
            production_budget._require_batch_budget(deadline)
        for completed in (-1, 85, True):
            with self.subTest(invalid=completed), self.assertRaises(ValueError):
                production_budget.condition_deadline(initial, completed=completed, full_local=True)

    def test_selected_condition_budget_boundaries(self) -> None:
        for count, seconds in ((0, 1200), (9, 1200), (10, 2400), (18, 2400),
                               (19, 3600), (27, 3600), (28, 3600), (57, 3600), (84, 3600)):
            with self.subTest(count=count), patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
                self.assertEqual(producer._batch_deadline(100.0, True, count), 100.0 + seconds)
        self.assertIsNone(producer._batch_deadline(100.0, False, 0))
        for count in (-1, 85, True):
            with self.subTest(invalid=count), self.assertRaises(ValueError):
                producer._batch_deadline(100.0, True, count)

    def test_ci_full_catalog_uses_workflow_deadline_and_partial_runs_keep_their_budget(self) -> None:
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
            self.assertIsNone(producer._batch_deadline(100.0, True, 84))
            self.assertEqual(producer._batch_deadline(100.0, True, 83), 3700.0)

    def test_batch_selection_rejects_invalid_inventory_and_limit(self) -> None:
        rows: list[gate.JsonObject] = [{"condition_id": str(index)} for index in range(12)]
        self.assertEqual(len(producer._select_batch_rows(rows, {"0", "1"}, 9)), 9)
        self.assertEqual(len(producer._select_batch_rows(rows, {"0", "1"}, None)), 10)
        self.assertEqual(producer._select_batch_rows(rows, {str(index) for index in range(12)}, None), [])
        for invalid_rows, complete, limit in ((rows, {"unknown"}, None),
                                               (rows + rows[:1], set(), None),
                                               (rows, set(), 0), (rows, set(), 85)):
            with self.subTest(limit=limit, complete=complete), self.assertRaises(ValueError):
                producer._select_batch_rows(invalid_rows, complete, limit)

    def test_catalog_default_batch_has_the_existing_budget_and_legacy_does_not(self) -> None:
        catalog_mode = producer._batch_mode(self.root / "catalog.json", None, None)
        legacy_mode = producer._batch_mode(None, None, None)
        self.assertTrue(catalog_mode)
        self.assertFalse(legacy_mode)
        self.assertEqual(
            producer._batch_deadline(100.0, catalog_mode, 0),
            100.0 + producer.BATCH_WORK_BUDGET_SECONDS,
        )
        self.assertIsNone(producer._batch_deadline(100.0, legacy_mode, 0))
        self.assertTrue(producer._batch_mode(None, 1, None))
        self.assertTrue(producer._batch_mode(None, None, self.root / "resume"))
