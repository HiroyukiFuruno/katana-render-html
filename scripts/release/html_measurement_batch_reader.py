from __future__ import annotations

import platform
from typing import cast
from unittest.mock import patch

import html_performance_host_load_validation as load_validation
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class BatchReaderTest(BatchFixture):
    def test_closed_batch_reader_reuses_only_complete_attempts(self) -> None:
        batch, _ = self.create_batch(complete_ids=("case-a",))
        build_facts = {"baseline": {"proof": "validated"}, "candidate": {"proof": "validated"}}
        with patch.object(gate, "current_source", return_value={}) as source, \
             patch.object(gate, "validate_expected_builds", return_value=build_facts) as builds, \
             patch.object(gate, "validate_attempt") as validate, \
             patch.object(gate, "committed_records", return_value={}) as records, \
             patch.object(load_validation, "verify_catalog_host_load") as host_load_check:
            receipt, _, attempts = producer.load_closed_batch(batch, self.root)
        self.assertEqual(receipt["completeConditionIds"], ["case-a"])
        self.assertEqual(len(attempts), 1)
        self.assertEqual(source.call_count, 2)
        builds.assert_called_once()
        validate.assert_called_once()
        self.assertIs(validate.call_args.kwargs["validated_builds"], build_facts)
        records.assert_called_once_with(self.root, "a" * 40, git_query=None)
        self.assertEqual(host_load_check.call_args.args[1], attempts)

    def test_produce_rejects_selected_previously_failed_resume_before_build(self) -> None:
        batch, _ = self.create_batch(complete_ids=("case-a",), policy_accepted=False)
        catalog = [cast(producer.CatalogCondition, {"condition_id": value})
                   for value in ("case-a", "case-b", "case-c")]
        decisions = [True, False]

        def validate(*_args: object, **kwargs: object) -> None:
            cast(list[bool], kwargs["memory_acceptance_sink"]).append(decisions.pop(0))

        with (patch.object(platform, "system", return_value="Darwin"),
              patch.object(platform, "machine", return_value="arm64"),
              patch.object(load_validation, "require_html_owner_cpu_observer_sources"),
              patch.object(load_validation, "verify_catalog_host_load"),
              patch("html_production_closed_batch._reassessment_candidates", side_effect=lambda _bundle, attempts: attempts),
              patch("html_production_select_conditions._require_cpu_busy_resume"),
              patch("html_production_select_conditions._make_git_query", return_value=None),
              patch.object(gate, "current_source", return_value={}),
              patch.object(gate, "validate_expected_builds", return_value={}),
              patch.object(gate, "validate_attempt", side_effect=validate),
              patch.object(gate, "committed_records", return_value={}),
              patch("html_production_select_conditions.load_catalog_conditions", return_value=(catalog, None, None, None)),
              patch("html_production_prepare_builds.guarded_arm_build") as build,
              patch("html_production_collect_conditions._collect_condition_worker_pairs") as worker):
            with self.assertRaisesRegex(ValueError, "already has a recorded attempt"):
                producer.produce(self.root, self.root / "tmp/selected", catalog_manifest_path=self.root / "catalog",
                                 resume_batch=batch, condition_ids=["case-b"])
        build.assert_not_called()
        worker.assert_not_called()

    def test_selected_catalog_row_seals_only_its_partial_receipt(self) -> None:
        rows: list[gate.JsonObject] = [{"condition_id": name}
                                      for name in ("case-a", "case-b", "case-c")]
        selected = producer._select_batch_rows(rows, set(), None, ["case-b"])
        selected_ids = [gate._text(row["condition_id"], "selected id") for row in selected]
        batch, _ = self.create_batch(condition_ids=selected_ids, complete_ids=selected_ids)
        receipt = gate.read_json(batch / "batch-receipt.json")
        self.assertEqual(receipt["conditionIds"], ["case-b"])
        self.assertEqual(receipt["completeConditionIds"], ["case-b"])
        self.assertIs(receipt["formalAccepted"], False)
