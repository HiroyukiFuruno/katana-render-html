from __future__ import annotations

import json
import os
from unittest.mock import patch

import html_performance_retained_runs as retention
import verify_html_performance_evidence as gate
from html_measurement_retained_fixture import RetainedFixture


class RetainedCandidatesTest(RetainedFixture):
    def test_repeated_runs_retain_only_marked_reference_and_latest_candidate(self) -> None:
        with retention.managed_output(self.root) as baseline:
            self.mark(self.seal(baseline, "baseline"))
        retained_bytes = []
        for index in range(5):
            with retention.managed_output(self.root) as candidate:
                self.seal(candidate, str(index))
                (candidate / "stdout.raw").write_bytes(b"observation")
            self.assertEqual(set(self.namespace.iterdir()), {baseline.parent, candidate.parent})
            retained_bytes.append(sum(path.stat().st_size for path in self.namespace.rglob("*") if path.is_file()))
        self.assertEqual(len(set(retained_bytes)), 1)
        with self.assertRaises(RuntimeError):
            with retention.managed_output(self.root) as failed:
                failed.mkdir()
                (failed / "stdout.raw").write_bytes(b"failed")
                raise RuntimeError("interrupted")
        self.assertEqual(set(self.namespace.iterdir()), {baseline.parent, candidate.parent})
        self.mark(gate.sha256(candidate / "bundle/bundle.json"))
        with retention.managed_output(self.root):
            pass
        self.assertEqual(set(self.namespace.iterdir()), {candidate.parent})
        with retention.managed_output(self.root) as replacement:
            self.seal(replacement, "replacement")
        self.assertEqual(set(self.namespace.iterdir()), {candidate.parent, replacement.parent})

    def test_closed_partial_pair_survives_without_any_completed_condition(self) -> None:
        with retention.managed_output(self.root) as candidate:
            checksum = self.seal(candidate, "partial")
            receipt = candidate / "batch-receipt.json"
            snapshot = gate.read_json(receipt)
            partial = candidate / "partial-condition.json"
            partial.write_text("{}")
            snapshot.update({
                "schema": "krr-html-performance-batch-receipt-v3",
                "completeConditionIds": [],
                "partialConditionRef": {"path": str(partial), "sha256": gate.sha256(partial)},
            })
            receipt.write_text(json.dumps(snapshot))
        self.assertTrue(candidate.is_dir())
        self.assertTrue(retention._sealed_candidate(candidate.parent, checksum))
        self.assertFalse(retention._formal_candidate(candidate.parent))
        partial.write_text('{"changed": true}')
        self.assertFalse(retention._sealed_candidate(candidate.parent, checksum))

    def test_cleanup_preserves_reserved_proof_and_reclaims_unreserved_runs(self) -> None:
        with retention.managed_output(self.root) as output:
            self.seal(output, "reserved")
            proof = output / "proof"
            proof.write_bytes(b"protected")
        original = proof.stat()
        with patch.dict(os.environ, {"CARGO_CAPACITY_PROTECTED_REFS": json.dumps([str(proof)])}):
            with retention.managed_output(self.root) as older:
                self.seal(older, "superseded")
            with retention.managed_output(self.root) as current:
                self.seal(current, "current")
        self.assertEqual(proof.stat(), original)
        self.assertEqual(proof.read_bytes(), b"protected")
        self.assertFalse(older.parent.exists())
        self.assertTrue(current.parent.is_dir())

    def test_latest_sealed_rejection_survives_without_replacing_accepted_candidate(self) -> None:
        with retention.managed_output(self.root) as accepted:
            self.seal(accepted, "accepted")
        for number in range(2):
            with retention.managed_output(self.root) as rejected:
                self.seal(rejected, f"rejected-{number}")
                receipt = rejected / "batch-receipt.json"
                data = json.loads(receipt.read_text())
                data.update(conditionIds=["case"], completeConditionIds=[], policyAccepted=False,
                            formalAccepted=False, attempts=[{"condition": "case"}])
                receipt.write_text(json.dumps(data))
            self.assertEqual(set(self.namespace.iterdir()), {accepted.parent, rejected.parent})
            self.assertFalse((rejected.parent / retention._CANDIDATE).exists())
        with retention.managed_output(self.root) as replacement:
            self.seal(replacement, "replacement")
        self.assertEqual(set(self.namespace.iterdir()), {replacement.parent, rejected.parent})

    def test_mixed_rejection_survives_a_newer_partial_candidate(self) -> None:
        with retention.managed_output(self.root) as mixed:
            self.seal(mixed, "mixed")
            receipt = mixed / "batch-receipt.json"
            data = json.loads(receipt.read_text())
            data.update(schema="krr-html-performance-batch-receipt-v3",
                        conditionIds=["condition", "failed"], policyAccepted=False,
                        formalAccepted=False, attempts=[{"condition": "condition"}, {"condition": "failed"}],
                        partialConditionRef={"path": "partial.json", "sha256": "a" * 64})
            receipt.write_text(json.dumps(data))
        proof = mixed / "bundle/bundle.json"
        identity = proof.stat().st_ino
        with retention.managed_output(self.root) as partial:
            self.seal(partial, "partial")
        self.assertEqual(proof.stat().st_ino, identity)
        self.assertEqual(set(self.namespace.iterdir()), {mixed.parent, partial.parent})

    def test_cleanup_rejects_absent_or_invalid_protected_reference_before_removal(self) -> None:
        self.namespace.mkdir(parents=True)
        interrupted = self.namespace / ("run-" + "f" * 32)
        interrupted.mkdir()
        for value in (json.dumps([str(interrupted / "missing")]), "invalid JSON"):
            with self.subTest(value=value):
                with patch.dict(os.environ, {"CARGO_CAPACITY_PROTECTED_REFS": value}):
                    with self.assertRaises((FileNotFoundError, RuntimeError)):
                        retention.reconcile_reference(self.root)
                self.assertTrue(interrupted.is_dir())
