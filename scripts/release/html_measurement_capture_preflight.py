from __future__ import annotations

import base64
import hashlib
import os
import platform
import subprocess
from unittest.mock import Mock, patch

import html_performance_reference as reference
import html_performance_remote_evidence as remote_evidence
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_sync import RuntimeFixture


class CapturePreflightTest(RuntimeFixture):
    def test_public_producer_rejects_unaccepted_html84_before_build(self) -> None:
        manifest = self.root / "catalog-stage90-captures.json"
        pins: tuple[producer.FilePin, producer.FilePin] = (
            {"path": str(manifest), "sha256": "a" * 64},
            {"path": str(self.root / "plan.json"), "sha256": "b" * 64},
        )
        binary_refs = gate.CatalogBinaryRefs(pins[0], pins[1], pins[0], pins[1])
        validation = {"acceptance": False, "fontIdentityEquivalence": "not-established"}
        validator = ["bun", "run", "scripts/html/fidelity-acceptance-cli.ts",
                     "catalog-stage90-validate-captures", pins[0]["path"], pins[1]["path"]]
        completed = subprocess.CompletedProcess(validator, 0, stdout=b"{}", stderr=b"")
        for with_wrapper in (False, True):
            with self.subTest(with_wrapper=with_wrapper), \
                 patch.object(platform, "system", return_value="Darwin"), \
                 patch.object(platform, "machine", return_value="arm64"), \
                 patch("html_production_select_conditions.load_catalog_conditions",
                              return_value=([], *pins, binary_refs)), \
                 patch("html_production_validate_sources.source", return_value={"head": "a" * 40}), \
                 patch("html_production_validate_sources._measurement_command", return_value=completed) as run, \
                 patch("html_production_validate_sources._validate_catalog_capture_envelope", return_value=validation), \
                 patch("html_production_select_reference.load_reference_parent") as load_reference, \
                 patch.object(reference, "active_reference_at_commit") as select_reference, \
                 patch("html_production_select_conditions.command") as build:
                with self.assertRaisesRegex(ValueError, "HTML84 visual acceptance is not established"):
                    producer.produce(
                        self.root, self.output, catalog_manifest_path=manifest,
                        reference_parent_wrapper=self.root / "wrapper.json" if with_wrapper else None,
                        reference_parent_wrapper_sha256="c" * 64 if with_wrapper else None,
                    )
                run.assert_called_once_with(
                    validator, cwd=self.root, role="preflight",
                    log_directory=self.output.parent / f"{self.output.name}.lifecycle",
                )
                load_reference.assert_not_called()
                select_reference.assert_not_called()
                build.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_private_catalog_diagnostic_keeps_unaccepted_state_explicit(self) -> None:
        diagnostic = {"acceptance": False, "fontIdentityEquivalence": "not-established"}
        gate._require_html84_acceptance(diagnostic, diagnostic=True)
        with self.assertRaisesRegex(ValueError, "HTML84 visual acceptance is not established"):
            gate._require_html84_acceptance(diagnostic)

    def test_resume_rejects_changed_or_dirty_program_before_inventory(self) -> None:
        def checkout(checksum: str, status: bytes) -> gate.JsonObject:
            path = str(self.root / "scripts/program.py")
            material = f"{path}\0{checksum}\0{1}\n"
            return {"schema": "krr-html-performance-live-source-observation-v1", "root": str(self.root),
                "head": "a" * 40, "indexSha256": "c" * 64,
                "statusBase64": base64.b64encode(status).decode(),
                "manifest": {"schema": "krr-native-build-source-manifest-v1",
                    "files": [{"path": path, "sha256": checksum, "size": 1}],
                    "digest": hashlib.sha256(material.encode()).hexdigest()}}
        old = checkout("a" * 64, b"")
        cases = ((checkout("b" * 64, b""), "live program source differs from Git"),
                 (checkout("a" * 64, b" M scripts/program.py\0"), "uncommitted changes"))
        receipt: gate.JsonObject = {"epochContextRef": {"path": "/epoch", "sha256": "e" * 64},
                                    "completeConditionIds": []}
        resumed = Mock(spec=gate.Bundle)
        resumed.json.return_value = {"programSource": old}
        origin = Mock(spec=gate.Bundle)
        origin.relative_reference.return_value = {"path": "/artifact", "sha256": "f" * 64}
        origin.json.side_effect = [{"sourceBeforeRef": "source"}, {"head": "a" * 40}]
        fixed: typed_producer.FixedEpochContextInput = {"directory": self.root,
            "manifest_sha256": "1" * 64, "artifact_path": "artifact", "artifact_sha256": "2" * 64,
            "head": "a" * 40, "workers": {}}
        manifest = self.root / "catalog.json"
        pin: typed_producer.FilePin = {"path": str(manifest), "sha256": "d" * 64}
        binary_refs = gate.CatalogBinaryRefs(pin, pin, pin, pin)
        for live, message in cases:
            with self.subTest(message=message), patch.dict(os.environ), \
                 patch.object(platform, "system", return_value="Darwin"), \
                 patch.object(platform, "machine", return_value="arm64"), \
                 patch("html_production_select_conditions.load_closed_batch", return_value=(receipt, resumed, [])), \
                 patch("html_production_select_conditions._require_cpu_busy_resume"), \
                 patch("html_production_select_conditions.load_catalog_conditions", return_value=([], pin, pin, binary_refs)), \
                 patch("html_production_select_conditions._make_git_query", return_value=None), \
                 patch.object(remote_evidence, "validate_fixed_epoch_candidate_origin"), \
                 patch.object(gate, "Bundle", return_value=origin), \
                 patch("html_production_validate_sources._live_checkout", return_value=live), \
                 patch("html_verify_program_auth.committed_records", return_value={"scripts/program.py": ("a" * 64, 1)}), \
                 patch("html_verify_program_auth._git_output", return_value=b"100644 blob abc\tscripts/program.py\0"), \
                 patch("html_production_context.inventory") as inventory, \
                 patch("html_production_observe_start.context") as context:
                origin.json.side_effect = [{"sourceBeforeRef": "source"}, {"head": "a" * 40}]
                with self.assertRaisesRegex(ValueError, message):
                    producer.produce(self.root, self.output, catalog_manifest_path=manifest,
                                     resume_batch=self.root / "closed", fixed_epoch=fixed)
                inventory.assert_not_called()
                context.assert_not_called()
