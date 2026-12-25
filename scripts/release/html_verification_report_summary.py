from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import json_array

if TYPE_CHECKING:
    from verify_html_performance_evidence import Bundle


class ReportSummaryTest(MeasurementFixture):
    def _summary_validation_fixture(
        self, *, field: str, value: int,
    ) -> tuple[Bundle, list[JsonObject]]:
        source_pair = gate._object(gate.read_json(self.expected_paths[0])["sourcePair"], "source pair")
        self.transport["attempts"] = []
        for index in range(84):
            condition_id = f"paired-condition-{index}"
            expected = {"catalogCondition": {"condition_id": condition_id},
                        "sourcePair": {"before": source_pair["before"]}}
            refs = [
                self.add_file(
                    f"/captured/summary/{field}/{index}/{name}.json",
                    f"summary/{field}/{index}/{name}.json", payload,
                )
                for name, payload in (("expected", expected), ("result", {}), ("manifest", {}))
            ]
            json_array(self.transport["attempts"]).append(
                {"expected": refs[0], "result": refs[1], "pairManifest": refs[2]}
            )
        summaries: list[JsonObject] = []
        for index in range(72):
            summaries.append({
                "catalogCondition": {"condition_id": f"paired-condition-{index}"},
                "comparisonStatus": "paired", "candidateSamples": 25,
                "sampleRecords": 50, "phaseRecords": len(gate.PHASES) * 50,
            })
        for condition_id in gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES:
            summaries.append({
                "catalogCondition": {"condition_id": condition_id},
                "comparisonStatus": "nonComparable", "candidateSamples": 25,
                "sampleRecords": 25, "phaseRecords": len(gate.PHASES) * 25,
            })
        summaries[0][field] = value
        self.save_transport()
        return gate.Bundle(self.bundle), summaries

    def test_catalog_summary_rejects_mutated_72_12_sample_and_phase_totals(self) -> None:
        mutations = (
            ("candidateSamples", 2_099),
            ("sampleRecords", 3_899),
            ("phaseRecords", 23_399),
        )
        for field, value in mutations:
            with self.subTest(field=field):
                bundle, summaries = self._summary_validation_fixture(field=field, value=value)
                with (patch("html_verify_measurements.validate_attempt", side_effect=summaries),
                      patch("html_performance_host_load_validation.verify_catalog_host_load")):
                    with self.assertRaisesRegex(
                        ValueError, "catalog candidate/sample/phase totals differ",
                    ):
                        gate._verify(
                            self.bundle, self.root, require_catalog=False,
                            diagnostic_catalog=True,
                        )
