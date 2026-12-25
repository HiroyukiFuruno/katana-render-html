from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_worker_condition import ConditionFixture
from html_performance_host_load_test_support import cpu_times
from html_production_worker_types import CompletedWorkerPair


class IncompletePairTest(ConditionFixture):
    def test_fixed_reference_saves_two_samples_when_the_third_hits_the_load_limit(self) -> None:
        self._resume_after(2)

    def test_fixed_reference_resumes_final_sample_only(self) -> None:
        self._resume_after(24)

    def _resume_after(self, accepted: int) -> None:
        full_pairs, remaining = divmod(accepted, 5)
        completed: list[CompletedWorkerPair] = []
        candidate, binary, snapshot, arms, expected, row = self._condition_case()
        condition: gate.JsonObject = {"condition_id": "test/top/800x600@1", "case_id": "test", "state": "top",
                                      "operation_kind": "test", "fixture_path": str(self.fixture)}
        expected.update({"catalogCondition": condition, "operationEvidenceRef": snapshot})
        row.update({**condition, "catalog": True, "operation_evidence": snapshot})
        checkpoints: list[gate.JsonObject] = []
        payload = self._worker_report_sample(expected)
        payload["catalog_condition"] = {"profile": "catalog-plan84",
            **{key: value for key, value in condition.items() if key != "fixture_path"},
            "operation_evidence_sha256": snapshot["sha256"]}
        failure = producer.WorkerHostLoadExhausted("host load remained above limit")
        load = {"before": 0.1, "after": 0.2}
        refs = [snapshot]

        def worker(_build: typed_producer.ArmBuildResult, sample: int, fixture: Path, output: Path,
                   plan: Path, width: int, height: int, scale: int, *_args: object, **_kw: object
                   ) -> tuple[gate.JsonObject, dict[str, float], list[gate.JsonObject]]:
            if len(completed) == full_pairs and sample == remaining:
                raise failure
            data = {**payload, "sample": sample}
            folder = self.root / f"worker-{len(completed)}-{sample}"
            folder.mkdir()
            raw = [producer.write(folder / "stdout.raw", data)]
            stderr = folder / "stderr.raw"
            stderr.write_bytes(b"")
            raw.append({"path": str(stderr), "sha256": gate.sha256(stderr)})
            lifecycle = producer.write(folder / "lifecycle.json", {
                "schema": "krr-performance-command-lifecycle-v1", "role": "worker", "exitCode": 0,
                "identity": {"pid": 1}, "groupClosed": True, "rawFdsClosed": True,
                "failure": None, "cleanupFailure": None, "raw": raw,
                "argv": [str(binary), "--worker", str(sample), str(fixture), str(output), str(plan),
                         str(width), str(height), str(scale)],
            })
            record: gate.JsonObject = {"sample": sample, "attempt": 1, "accepted": True, "workerStarted": True,
                      "actualExit": 0, "loadRatioBefore": 0.1, "loadRatioAfter": 0.2,
                      "binarySha256Before": candidate.binary_sha256, "binarySha256After": candidate.binary_sha256,
                      "lifecycle": lifecycle, "hostLoad": {"schema": "krr-host-cpu-busy-v1",
                        "method": "psutil.cpu_times_percent", "version": "7.2.2", "sampleIntervalSeconds": 1.0,
                        "intervalBeforeSeconds": 1.0, "intervalDuringSeconds": 1.1,
                        "cpuTimesBefore": cpu_times(10.0, 90.0), "cpuTimesDuring": cpu_times(20.0, 80.0)}}
            pin = producer.write(folder / "attempt.json", record)
            refs.extend([*raw, lifecycle, pin])
            return data, load, [{**record, "attemptRecord": pin}]

        with patch("html_production_pairs.collect_worker_sample", side_effect=worker):
            with self.assertRaises(producer.WorkerHostLoadExhausted):
                producer._collect_condition_worker_pairs(
                    folder=self.root / "condition", row=row, expected=expected,
                    fixture=self.fixture, plan_path=self.plan, width=800, height=600,
                    viewport=self.viewport, builds={"candidate": candidate},
                    binaries={"candidate": binary}, arms=arms, root=self.root,
                    lifecycle=self.logs, lock=self.plan, snapshot=snapshot,
                    environment_sha="e" * 64, frozen_reference_candidate=True,
                    on_completed_pair=completed.append, on_incomplete_pair=checkpoints.append,
                )
        self.assertEqual(len(completed), full_pairs)
        refs.extend(pair.report for pair in completed)
        (checkpoint,) = checkpoints
        report_pin = gate._object(checkpoint["report"], "test incomplete worker report")
        report_path = Path(gate._text(report_pin["path"], "test incomplete worker path"))
        self.assertEqual(gate.sha256(report_path), report_pin["sha256"])
        report = gate.read_json(report_path)
        self.assertEqual(report["sample_count"], remaining)
        self.assertEqual(report["samples"], [{**payload, "sample": i} for i in range(remaining)])
        order = gate._object(checkpoint["order"], "test incomplete worker order")
        self.assertEqual(order["workerLoads"], [load] * remaining)
        self.assertFalse(Path(gate._text(order["output"], "test full worker report")).exists())
        endpoint = {"before": snapshot, "end": snapshot}
        saved_expected = producer.write(self.root / "saved-expected.json", {
            **expected, "reportPins": [pair.report for pair in completed],
            "sourcePair": {**endpoint, "snapshot": snapshot}, "endpointRefs": endpoint,
        })
        pair_manifest = producer.write(self.root / "partial-pair.json", {
            "measurement_status": "fixedReference", "measurement_executed": True,
            "condition_id": condition["condition_id"], "input_sha256": expected["fixture_sha256"],
            "environment_sha256": expected["provenance"]["environment_sha256"],
            "order": [pair.order for pair in completed], "incompletePair": checkpoint,
        })
        partial = producer.write(self.root / "partial-condition.json", {
            "schema": "krr-html-performance-partial-condition-v1", "conditionId": condition["condition_id"],
            "expected": saved_expected, "pairManifest": pair_manifest,
        })
        folder = self.root / "sealed"
        folder.mkdir()
        bundle_dir = folder / "bundle"
        report_ref: typed_producer.FilePin = {"path": str(report_path), "sha256": gate.sha256(report_path)}
        producer.write_transport_bundle(bundle_dir, "a" * 40,
                                        [*refs, saved_expected, pair_manifest, partial, report_ref], [])
        producer.write_batch_receipt(folder, head="a" * 40, source_before=snapshot, source_end=snapshot,
            context_before=snapshot, context_end=snapshot, build_artifacts={}, build_pins=[],
            condition_ids=[], complete_condition_ids=[], policy_accepted=False, attempts=[],
            bundle=bundle_dir, catalog_validation=snapshot, partial_condition=partial)
        receipt, bundle, attempts = producer.load_closed_batch(folder, self.root)
        self.assertEqual(attempts, [])
        pairs, prefix = producer._resume_partial_worker_pairs(bundle, receipt, bundle.json(partial), expected, snapshot)
        self.assertEqual(set(pairs), set(range(full_pairs)))
        self.assertIsNotNone(prefix)
        with patch("html_production_pairs.collect_worker_sample", side_effect=lambda _build, sample, *_args, **_kw: (
                {**payload, "sample": sample}, load, [],
        )) as collect:
            result = producer._collect_condition_worker_pairs(
                folder=self.root / "resumed", row=row, expected=expected,
                fixture=self.fixture, plan_path=self.plan, width=800, height=600,
                viewport=self.viewport, builds={"candidate": candidate},
                binaries={"candidate": binary}, arms=arms, root=self.root,
                lifecycle=self.logs, lock=self.plan, snapshot=snapshot,
                environment_sha="e" * 64, frozen_reference_candidate=True,
                resumed_pairs=pairs, resumed_incomplete=prefix,
            )
        self.assertEqual(collect.call_count, 25 - accepted)
        self.assertEqual([call.args[1] for call in collect.call_args_list], [i % 5 for i in range(accepted, 25)])
        for i in range(full_pairs):
            self.assertEqual(result.order[i], completed[i].order)
            self.assertEqual(result.report_pins[i], completed[i].report)
        self.assertEqual(result.order[full_pairs]["workerOutput"], order["output"])
        self.assertNotEqual(result.order[full_pairs]["output"], order["output"])
        self.assertFalse(Path(gate._text(order["output"], "original worker output")).exists())
        final = gate.read_json(result.reports[full_pairs])
        self.assertEqual(final["samples"], [{**payload, "sample": sample} for sample in range(5)])
        self.assertEqual(gate.read_json(report_path), report)

        raw_copy = bundle.file(refs[1])
        changed_raw = raw_copy.with_name("modified-stdout.raw")
        changed_raw.write_bytes(b'{"sample": 0}')
        changed_raw.replace(raw_copy)
        with self.assertRaisesRegex(ValueError, "original pin mismatch"):
            producer._resume_partial_worker_pairs(bundle, receipt, bundle.json(partial), expected, snapshot)

        broken = self.root / "without-prefix-report"
        broken.mkdir()
        broken_bundle = broken / "bundle"
        producer.write_transport_bundle(broken_bundle, "a" * 40,
                                        [*refs, saved_expected, pair_manifest, partial], [])
        producer.write_batch_receipt(broken, head="a" * 40, source_before=snapshot, source_end=snapshot,
            context_before=snapshot, context_end=snapshot, build_artifacts={}, build_pins=[],
            condition_ids=[], complete_condition_ids=[], policy_accepted=False, attempts=[],
            bundle=broken_bundle, catalog_validation=snapshot, partial_condition=partial)
        with self.assertRaisesRegex(ValueError, "incomplete worker report missing from bundle"):
            producer.load_closed_batch(broken, self.root)
