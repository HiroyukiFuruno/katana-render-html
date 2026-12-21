from __future__ import annotations

from unittest.mock import patch

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class FixedResumeTest(BatchFixture):
    def test_fixed_resume_revalidates_attempts_after_origin(self) -> None:
        batch, _ = self.create_batch(condition_ids=("case-a",), fixed_epoch_fixture=True)
        origin: typed_producer.FixedEpochContextInput = {
            "directory": self.root, "manifest_sha256": "1" * 64,
            "artifact_path": "artifact", "artifact_sha256": "2" * 64,
            "head": "a" * 40, "workers": {},
        }
        with patch("html_production_closed_batch._resume_fixed_source_pins") as select, \
             patch.object(gate, "committed_records", return_value={}), \
             patch.object(gate, "current_source", side_effect=AssertionError("current source")), \
             patch.object(gate, "validate_expected_builds", return_value={}) as builds, \
             patch.object(gate, "validate_attempt") as attempt, \
             patch("html_production_closed_batch._verify_completed_host_load") as host:
            producer.load_closed_batch(batch, self.root, fixed_epoch=origin)
            select.assert_called_once()
            builds.assert_called_once()
            attempt.assert_called_once()
            host.assert_called_once()
            self.assertIsNone(attempt.call_args.kwargs["shared_source"])
            self.assertEqual(attempt.call_args.kwargs["reuse_context"].eligible_head, "a" * 40)
            select.side_effect = ValueError("origin rejected")
            builds.reset_mock()
            attempt.reset_mock()
            host.reset_mock()
            with self.assertRaisesRegex(ValueError, "origin rejected"):
                producer.load_closed_batch(batch, self.root, fixed_epoch=origin)
            builds.assert_not_called()
            attempt.assert_not_called()
            host.assert_not_called()

    def test_fixed_empty_closed_batch_preserves_program_origin(self) -> None:
        directory = self.root / "empty-fixed"
        source = producer.write(directory / "source.json", {"head": "a" * 40})
        before = producer.write(directory / "before.json", {})
        end = producer.write(directory / "end.json", {})
        epoch_context = producer.write(directory / "epoch.json", {"programSource": {"head": "b" * 40}})
        artifacts = {role: producer.write(directory / (role + ".json"), {"role": role})
                     for role in ("baseline", "candidate")}
        bundle_path = directory / "bundle"
        producer.write_transport_bundle(bundle_path, "a" * 40,
                                        [source, before, end, epoch_context, *artifacts.values()], [])
        producer.write_batch_receipt(directory, head="a" * 40, source_before=source, source_end=source,
            context_before=before, context_end=end, build_artifacts=artifacts, build_pins=[],
            condition_ids=[], complete_condition_ids=[], policy_accepted=True, attempts=[],
            bundle=bundle_path, epoch_context=epoch_context)
        origin: typed_producer.FixedEpochContextInput = {
            "directory": directory, "manifest_sha256": "1" * 64, "artifact_path": "candidate",
            "artifact_sha256": "2" * 64, "head": "a" * 40, "workers": {},
        }
        with patch("html_production_closed_batch._resume_fixed_source_pins") as authenticate:
            receipt, _, attempts = producer.load_closed_batch(directory, self.root, fixed_epoch=origin)
            self.assertEqual(receipt["epochContextRef"], epoch_context)
            self.assertEqual(attempts, [])
            authenticate.assert_called_once()
            authenticate.side_effect = ValueError("origin differs")
            with self.assertRaisesRegex(ValueError, "origin differs"):
                producer.load_closed_batch(directory, self.root, fixed_epoch=origin)
