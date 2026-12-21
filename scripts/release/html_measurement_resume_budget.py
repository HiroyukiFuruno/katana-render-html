from __future__ import annotations

import platform
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock, patch

import html_performance_host_load_validation as load_validation
import html_performance_remote_evidence as remote_evidence
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_catalog import CatalogFixture


class ResumeBudgetTest(CatalogFixture):
    def test_resume_budget_starts_once_after_closed_batch_validation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            origin: typed_producer.FixedEpochContextInput = {
                "directory": root / "origin", "manifest_sha256": "a" * 64,
                "artifact_path": "candidate.json", "artifact_sha256": "b" * 64,
                "head": "c" * 40, "workers": {},
            }
            clock = [100.0]
            events: list[str] = []
            deadline = producer._batch_deadline
            marker = ValueError("origin reached")

            def load(*_args: object, **_kwargs: object) -> tuple[dict[str, object], Mock, list[object]]:
                events.append("closed")
                clock[0] += producer.BATCH_WORK_BUDGET_SECONDS + 30
                return {"completeConditionIds": []}, Mock(), []

            def cpu(*_args: object) -> None:
                events.append("cpu")
                clock[0] += 10

            def catalog(*_args: object) -> tuple[list[object], None, None, None]:
                events.append("catalog")
                clock[0] += 30
                return [], None, None, None

            def start_budget(started: float, enabled: bool, selected_count: int) -> float | None:
                events.append("deadline")
                return deadline(started, enabled, selected_count)

            with (patch.object(platform, "system", return_value="Darwin"),
                  patch.object(platform, "machine", return_value="arm64"),
                  patch.object(load_validation, "require_html_owner_cpu_observer_sources"),
                  patch("html_production_select_conditions._make_git_query", return_value=Mock()),
                  patch.object(time, "monotonic", side_effect=lambda: clock[0]),
                  patch("html_production_select_conditions.load_closed_batch", side_effect=load),
                  patch("html_production_select_conditions._require_cpu_busy_resume", side_effect=cpu),
                  patch("html_production_select_conditions._batch_deadline", side_effect=start_budget) as start,
                  patch("html_production_select_conditions.load_catalog_conditions", side_effect=catalog),
                  patch.object(remote_evidence, "validate_fixed_epoch_candidate_origin", side_effect=marker)):
                with self.assertRaises(ValueError) as caught:
                    producer.produce(root, root / "tmp/output", catalog_manifest_path=root / "catalog",
                                     resume_batch=root / "closed", fixed_epoch=origin)
                self.assertIs(caught.exception, marker)
                self.assertEqual(events, ["closed", "cpu", "catalog", "deadline"])
                start.assert_called_once_with(1340.0, True, 0)
                limit = deadline(1340.0, True, 0)
                clock[0] = 2539.0
                producer._require_batch_budget(limit)
                clock[0] = 2540.0
                with self.assertRaises(producer.BatchBudgetExhausted):
                    producer._require_batch_budget(limit)

    def test_fixed_epoch_checks_original_source_end_before_live_observation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            origin: typed_producer.FixedEpochContextInput = {
                "directory": root / "origin", "manifest_sha256": "a" * 64,
                "artifact_path": "candidate.json", "artifact_sha256": "b" * 64,
                "head": "c" * 40, "workers": {},
            }
            artifact: gate.JsonObject = {"path": "/old/artifact", "sha256": "b" * 64}
            before_pin: gate.JsonObject = {"path": "/old/source-before.json", "sha256": "d" * 64}
            before: gate.JsonObject = {key: "fixed" for key in gate.SOURCE_KEYS}
            before["stableEndpoints"] = True
            good_end: gate.JsonObject = dict(before)
            marker = ValueError("live observation reached")
            for paths, end, expected in (
                ([], good_end, "missing or ambiguous"),
                (["/old/source-end.json", "/other/source-end.json"], good_end, "missing or ambiguous"),
                (["/old/source-end.json"], {**good_end, gate.SOURCE_KEYS[0]: "changed"}, "endpoints differ"),
                (["/old/source-end.json"], good_end, "live observation reached"),
            ):
                with self.subTest(paths=paths, expected=expected):
                    bundle = Mock()
                    bundle.relative_reference.return_value = artifact
                    bundle.manifest = {"files": [{"originalPath": path, "sha256": "e" * 64}
                                                  for path in paths]}
                    bundle.json.side_effect = lambda pin, end=end: (
                        {"sourceBeforeRef": before_pin} if pin == artifact else before
                        if pin == before_pin else end
                    )
                    with patch.object(platform, "system", return_value="Darwin"), \
                         patch.object(platform, "machine", return_value="arm64"), \
                         patch.object(load_validation, "require_html_owner_cpu_observer_sources"), \
                         patch("html_production_select_conditions.load_catalog_conditions", return_value=([], {}, {}, None)), \
                         patch.object(remote_evidence, "validate_fixed_epoch_candidate_origin"), \
                         patch.object(gate, "Bundle", return_value=bundle), \
                         patch("html_production_validate_sources._live_checkout", side_effect=marker) as live, \
                         patch("html_production_validate_sources._measurement_command") as measurement:
                        with self.assertRaisesRegex(ValueError, expected):
                            producer.produce(root, root / "tmp/output", catalog_manifest_path=root / "catalog",
                                reference_parent_wrapper=root / "baseline",
                                reference_parent_wrapper_sha256="f" * 64, fixed_epoch=origin)
                    self.assertEqual(live.call_count, int(expected == "live observation reached"))
                    measurement.assert_not_called()
                    self.assertFalse((root / "tmp/output").exists())
