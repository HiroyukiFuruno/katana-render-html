from __future__ import annotations

from typing import cast
from unittest.mock import patch

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_planned import PlannedFixture


class TransportClosureTest(PlannedFixture):
    def test_planned_context_refs_are_carried_and_conflicts_rejected(self) -> None:
        pin: gate.JsonObject = {"path": str(self.fixture), "sha256": gate.sha256(self.fixture)}
        expected: gate.JsonObject = {"operationPlanRef": pin, "domStateRef": pin}
        plan: tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject | None,
                    list[gate.JsonObject], list[gate.JsonObject], list[gate.JsonObject]] = (
            expected, pin, None, [], [], [pin])
        refs = producer._planned_transport_refs([plan], [], [], {})
        self.assertEqual(refs, [pin])
        conflicting = {**pin, "sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "pin conflicts"):
            producer._planned_transport_refs([plan], [cast(typed_producer.FilePin, conflicting)], [], {})

    def test_all_required_pins_are_checked_before_host_inventory(self) -> None:
        fixture = self.root / "tests/fixtures/html/interaction-fidelity.html"
        fixture.parent.mkdir(parents=True)
        fixture.write_text("<p>fixture</p>")
        self.row.update({"fixture": fixture, "fixture_sha256": gate.sha256(fixture)})
        lock = self.root / gate.HARNESS_ROOT / "Cargo.lock"
        lock.parent.mkdir(parents=True)
        lock.write_text("locked")
        binary: gate.JsonObject = {"path": str(self.fixture), "sha256": gate.sha256(self.fixture)}
        artifact = cast(typed_producer.FilePin, self.row["plan_pin"])
        arm: typed_producer.ArmPin = {"binary_sha256": gate.sha256(self.fixture),
            "source_snapshot_sha256": artifact["sha256"], "lock_sha256": gate.sha256(lock),
            "build_artifact_ref": artifact}
        arms = {gate.DEFAULT_BASELINE_ARM_ID: arm, "candidate": arm}
        binaries = {"baseline": binary, "candidate": binary}
        condition_refs = producer._preflight_condition_transport_refs([self.row], None)
        snapshot: gate.JsonObject = dict(artifact)
        with patch("html_verify_execution_inputs.LOCK_SHA", gate.sha256(lock)):
            refs = producer._preflight_planned_transport(self.root, [self.row], snapshot, arms, binaries,
                                                        None, {}, condition_refs, [], {}, None)
            self.assertIn({"path": str(lock), "sha256": gate.sha256(lock)}, refs)
        owner_lock = (lock.read_bytes(), gate.sha256(lock))
        with patch("html_verify_execution_inputs.LOCK_SHA", "0" * 64):
            refs = producer._preflight_planned_transport(
                self.root, [self.row], snapshot, arms, binaries,
                None, {}, condition_refs, [], {}, None, owner_lock,
            )
            self.assertIn({"path": str(lock), "sha256": owner_lock[1]}, refs)
        with patch("html_verify_execution_inputs.LOCK_SHA", gate.sha256(lock)):
            lock.write_text("changed")
            with self.assertRaisesRegex(ValueError, "SHA256 differs"):
                producer._preflight_planned_transport(self.root, [self.row], snapshot, arms, binaries,
                                                      None, {}, condition_refs, [], {}, None)
