from __future__ import annotations

import copy
import subprocess
from unittest.mock import patch

import html_performance_reference as reference
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_worker_condition import ConditionFixture


class PairReportsTest(ConditionFixture):
    def test_worker_report_uses_each_arm_source_and_lock_pins(self) -> None:
        candidate_build, _, _, _, expected, row = self._condition_case()
        parent = reference.ReferenceParentProof(
            reference.REFERENCE_ROLE, "candidate", "3" * 40, "a" * 64,
            self.build.binary_sha256, reference.PARENT_LOCK_SHA256,
            "d" * 64, "e" * 64, "f" * 64, (), self.root / "parent-build.json", self.binary,
        )
        artifact: typed_producer.FilePin = {
            "path": str(self.plan), "sha256": gate.sha256(self.plan)}
        arms = producer.expected_arm_pins(
            {"baseline": self.build, "candidate": candidate_build}, "c" * 64,
            {"baseline": artifact, "candidate": artifact}, reference_parent=parent,
            reference_contract=reference.reference_parent_contract(parent),
        )
        expected["arms"] = arms
        samples = [self._worker_report_sample(expected)]
        for arm, pins in arms.items():
            report = producer._build_worker_report(
                expected, row, arms, arm, 0, self.viewport, samples, None,
            )
            provenance = gate._object(report["provenance"], "worker provenance")
            self.assertEqual(provenance["source_snapshot_sha256"], pins["source_snapshot_sha256"])
            self.assertEqual(provenance["deps_lock_sha256"], pins["lock_sha256"])
            gate._validate_report(report, dict(expected))
            for key in ("source_snapshot_sha256", "deps_lock_sha256"):
                mutated = copy.deepcopy(report)
                gate._object(mutated["provenance"], "worker provenance")[key] = "0" * 64
                with self.subTest(arm=arm, key=key), self.assertRaisesRegex(
                    ValueError, f"{arm} provenance mismatch for {key}"
                ):
                    gate._validate_report(mutated, dict(expected))

    def test_condition_collection_rejects_unknown_baseline_failure_before_candidates(self) -> None:
        candidate_build, candidate_binary, snapshot, arms, expected, row = self._condition_case()
        calls = {"baseline": 0, "candidate": 0}

        def collect_sample(
            build: typed_producer.ArmBuildResult, *_args: object,
            **_kwargs: object,
        ) -> tuple[gate.JsonObject, dict[str, float], list[gate.JsonObject]]:
            if build is self.build:
                calls["baseline"] += 1
            else:
                calls["candidate"] += 1
            raise subprocess.CalledProcessError(7, ["worker"])

        with patch("html_production_pairs.collect_worker_sample", side_effect=collect_sample):
            self._assert_collection_raises(
                subprocess.CalledProcessError, folder=self.root / "condition",
                candidate=candidate_build, candidate_binary=candidate_binary,
                snapshot=snapshot, arms=arms, expected=expected, row=row,
            )
        self.assertEqual(calls, {"baseline": 1, "candidate": 0})

    def test_selected_catalog_row_collects_only_its_paired_workers(self) -> None:
        candidate, binary, snapshot, arms, expected, row = self._condition_case()
        rows: list[gate.JsonObject] = [{**row, "condition_id": name}
                                      for name in ("case-a", "case-b", "case-c")]
        selected = producer._select_batch_rows(rows, set(), None, ["case-b"])
        payload = self._worker_report_sample(expected)
        collections: list[typed_producer.ConditionWorkerCollection] = []
        with patch("html_production_pairs.collect_worker_sample", return_value=(
            payload, {"before": 0.0, "after": 0.0}, [],
        )) as collect:
            for item in selected:
                collections.append(self._collect_condition(
                    folder=self.root / gate._text(item["condition_id"], "condition id"),
                    candidate=candidate, candidate_binary=binary, snapshot=snapshot,
                    arms=arms, expected=expected, row=item,
                ))
        self.assertEqual([item["condition_id"] for item in selected], ["case-b"])
        self.assertEqual(len(collections), 1)
        self.assertEqual(collect.call_count, 50)
        self.assertEqual(sum(call.args[0] is self.build for call in collect.call_args_list), 25)
        self.assertEqual(sum(call.args[0] is candidate for call in collect.call_args_list), 25)
        self.assertEqual(collections[0].actual_phase_records, 25 * 2 * len(gate.PHASES))
