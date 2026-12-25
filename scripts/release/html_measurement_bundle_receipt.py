from __future__ import annotations

import tempfile
from pathlib import Path

import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_transport import TransportFixture


class BundleReceiptTest(TransportFixture):
    def test_formal_receipt_is_exclusive_and_binds_verified_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary).resolve()
            manifest = bundle / "bundle.json"
            manifest.write_text("{}")
            head = "a" * 40
            result: gate.JsonObject = {"head": head, "conditions": 84, "candidateConditions": 84,
                                       "performanceNonregression": True, "htmlStage90": {
                                           "acceptance": True, "fontIdentityEquivalence": "established"}}
            producer.write_formal_verification_receipt(bundle, head, result)
            receipt = gate.read_json(bundle / "producer-verification.json")
            self.assertEqual(receipt["bundleManifestSha256"], gate.sha256(manifest))
            self.assertEqual(receipt["result"], result)
            with self.assertRaises(FileExistsError):
                producer.write_formal_verification_receipt(bundle, head, result)

    def test_capacity_inputs_are_transported_with_recorded_pins(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            binding = self.capacity_binding(root)
            capacity_input = producer.write(root / "capacity-inputs.json", {
                "stateRef": {"path": str(binding.state), "sha256": binding.state_sha256},
                "protectedRegistryRef": {"path": str(binding.registry), "sha256": binding.registry_sha256},
            })
            incomplete = root / "incomplete"
            producer.write_transport_bundle(incomplete, "a" * 40, [capacity_input], [])
            missing = gate.Bundle(incomplete)
            with self.assertRaises(KeyError):
                gate._recorded_capacity_state(missing, missing.json(capacity_input))
            refs = [capacity_input, *producer.capacity_transport_refs(binding)]
            directory = root / "complete"
            producer.write_transport_bundle(directory, "a" * 40, refs, [])
            bundle = gate.Bundle(directory)
            value = bundle.json(capacity_input)
            self.assertEqual(gate._recorded_capacity_state(bundle, value),
                             (binding.state, binding.state_sha256))
            self.assertEqual(bundle.file(value["protectedRegistryRef"]).read_text(), binding.registry.name)
            self.assertEqual(bundle.file(refs[1]).read_text(), binding.document.name)
            bundle.file(value["stateRef"]).write_text("changed")
            with self.assertRaisesRegex(ValueError, "original pin mismatch"):
                gate._recorded_capacity_state(bundle, value)
