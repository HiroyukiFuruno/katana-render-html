from __future__ import annotations

import io
import sys
import tempfile
from unittest.mock import patch

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_catalog import CatalogFixture


class SelectionTest(CatalogFixture):
    def test_condition_selector_preserves_catalog_order_and_rejects_invalid_inputs(self) -> None:
        rows: list[gate.JsonObject] = [{"condition_id": value} for value in ("a", "b", "c")]
        self.assertEqual(producer._select_batch_rows(rows, set(), None, ["c", "a"]), [rows[0], rows[2]])
        self.assertEqual(producer._select_batch_rows(rows, {"b"}, None, ["c", "a"]), [rows[0], rows[2]])
        for requested, completed, limit in (
            (["a", "a"], set(), None),
            (["missing"], set(), None),
            (["b"], {"b"}, None),
            ([], set(), None),
            (["a"], set(), 1),
        ):
            with self.subTest(requested=requested, completed=completed, limit=limit):
                with self.assertRaises(ValueError):
                    producer._select_batch_rows(rows, completed, limit, requested)

    def test_condition_selector_keeps_existing_unselected_batch_behavior(self) -> None:
        rows: list[gate.JsonObject] = [{"condition_id": value} for value in ("a", "b", "c")]
        self.assertEqual(producer._select_batch_rows(rows, {"a"}, 1), [rows[1]])
        self.assertEqual(producer._select_batch_rows(rows, {"a"}, None), rows[1:])
        self.assertFalse(producer._batch_formal_acceptance(["a"], ["a"], True))

    def test_condition_selector_resumes_saved_group_before_earlier_unmeasured_condition(self) -> None:
        rows: list[gate.JsonObject] = [{"condition_id": value} for value in ("a", "b", "c")]
        self.assertEqual(
            producer._select_batch_rows(rows, {"c"}, 1, partial_condition_id="b"), [rows[1]],
        )
        self.assertEqual(
            producer._select_batch_rows(rows, {"c"}, None, partial_condition_id="b"), [rows[1], rows[0]],
        )
        self.assertEqual(
            producer._select_batch_rows(rows, {"c"}, None, ["a", "b"], partial_condition_id="b"),
            [rows[1], rows[0]],
        )
        for partial, requested in (("b", ["a"]), ("c", None), ("absent", None)):
            with self.subTest(partial=partial, requested=requested):
                with self.assertRaisesRegex(ValueError, "resume the interrupted condition first"):
                    producer._select_batch_rows(rows, {"c"}, None, requested, partial_condition_id=partial)

    def test_transport_orders_resumed_and_new_attempts_without_filling_gaps(self) -> None:
        catalog = ["a", "b", "c", "d"]
        attempts: list[dict[str, typed_producer.FilePin]] = [
            {"expected": {"path": name, "sha256": "a" * 64}} for name in ("d", "a", "b")
        ]
        self.assertEqual(
            typed_producer._catalog_ordered_attempts(catalog, ["d", "a", "b"], attempts),
            [attempts[1], attempts[2], attempts[0]],
        )
        for invalid_ids in (["d", "d", "b"], ["d", "a", "unknown"], ["d", "a"]):
            with self.subTest(attempt_ids=invalid_ids), self.assertRaises(ValueError):
                typed_producer._catalog_ordered_attempts(catalog, invalid_ids, attempts)

    def test_condition_cli_forwards_repeatable_ids(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root, output, capacity, manifest = self._catalog_cli_fixture(temporary)
            argv = self._catalog_cli_argv(root, output, capacity, manifest, "f" * 64,
                                         "--condition-id", "c", "--condition-id", "a")
            with patch.object(sys, "argv", argv), patch("html_production_cli.produce") as run:
                producer.main()
            run.assert_called_once_with(root, output, capacity, "f" * 64, manifest,
                                        condition_ids=["c", "a"])

    def test_condition_cli_rejects_duplicate_empty_and_max_before_production(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root, output, capacity, manifest = self._catalog_cli_fixture(temporary)
            for extra in (
                ("--condition-id", "a", "--condition-id", "a"),
                ("--condition-id", ""),
                ("--condition-id", "a", "--max-conditions", "1"),
                ("--condition-id", "a", "--same-binary-control", "a"),
            ):
                argv = self._catalog_cli_argv(root, output, capacity, manifest, "f" * 64, *extra)
                with (self.subTest(extra=extra), patch.object(sys, "argv", argv),
                      patch.object(sys, "stderr", io.StringIO()), patch("html_production_cli.produce") as run):
                    with self.assertRaises(SystemExit):
                        producer.main()
                    run.assert_not_called()
