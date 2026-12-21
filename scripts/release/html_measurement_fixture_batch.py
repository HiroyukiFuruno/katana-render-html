from __future__ import annotations

import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate


class BatchFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self._batch_counter = 0

    def create_batch(
        self,
        condition_ids: Sequence[str] = ("case-a", "case-b"),
        complete_ids: Sequence[str] | None = None,
        policy_accepted: bool = True,
        seal_receipt: bool = True,
        fixed_epoch_fixture: bool = False,
    ) -> tuple[Path, Path]:
        self._batch_counter += 1
        batch = self.root / f"batch-{self._batch_counter}"
        files: list[typed_producer.FilePin] = []
        source_before = producer.write(batch / "source-before.json", {"head": "a", "root": str(self.root)})
        source_end = producer.write(batch / "source-end.json", {"head": "a"})
        context_before = producer.write(batch / "context-before.json", {"stable": True})
        context_end = producer.write(batch / "context-end.json", {"stable": True})
        files.extend([source_before, source_end, context_before, context_end])
        epoch_context = (producer.write(batch / "epoch.json", {"programSource": {"head": "b" * 40}})
                         if fixed_epoch_fixture else None)
        if epoch_context is not None:
            files.append(epoch_context)
        attempts: list[dict[str, typed_producer.FilePin]] = []
        for condition_id in condition_ids:
            payload: gate.JsonObject = {
                "catalogCondition": {"condition_id": condition_id},
                "sourcePair": {"before": source_before, "end": source_end},
            }
            if epoch_context is not None:
                payload["sourcePair"] = {"schema": "krr-html-performance-source-epoch-v3",
                                         "epochContextRef": epoch_context}
            expected = producer.write(batch / f"{condition_id}-expected.json", payload)
            result = producer.write(batch / f"{condition_id}-result.json", {})
            manifest = producer.write(batch / f"{condition_id}-manifest.json", {})
            attempts.append({"expected": expected, "result": result, "pairManifest": manifest})
            files.extend([expected, result, manifest])
        bundle = batch / "bundle"
        producer.write_transport_bundle(bundle, "a" * 40, files, attempts)
        if seal_receipt:
            producer.write_batch_receipt(
                batch, head="a" * 40, source_before=source_before, source_end=source_end,
                context_before=context_before, context_end=context_end, build_artifacts={},
                build_pins=[], condition_ids=condition_ids,
                complete_condition_ids=condition_ids if complete_ids is None else complete_ids,
                policy_accepted=policy_accepted, attempts=attempts, bundle=bundle,
                epoch_context=epoch_context,
            )
        return batch, bundle

    @staticmethod
    def _non_comparable_results() -> list[gate.JsonObject]:
        return [
            {"comparisonStatus": "nonComparable", "policy": {
                "status": "nonComparable", "policyPass": False,
                "reason": "known baseline fragment navigation refusal",
                "conditionId": condition_id, "fragment": fragment,
                "candidateOperationalPass": True, "candidateSamples": 25,
                "phaseRecords": len(gate.PHASES) * 25,
            }}
            for condition_id, fragment in gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES.items()
        ]
