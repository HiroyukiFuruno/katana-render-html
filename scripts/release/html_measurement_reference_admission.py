from __future__ import annotations

import platform
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import html_performance_host_load_validation as load_validation
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_catalog import CatalogFixture


class ReferenceAdmissionTest(CatalogFixture):
    def test_reference_parent_cli_forwards_explicit_wrapper_pin(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            output = root / "tmp/evidence"
            capacity = root / "capacity.json"
            manifest = root / "catalog-stage90-captures.json"
            wrapper = root / "reference-parent-wrapper.json"
            with patch.object(sys, "argv", [
                "produce_html_performance_evidence.py", "--repo", str(root),
                "--output", str(output), "--capacity-binding", str(capacity),
                "--capacity-binding-sha256", "h" * 64, "--catalog-plan", str(manifest),
                "--reference-parent-wrapper", str(wrapper),
                "--reference-parent-wrapper-sha256", "i" * 64,
            ]), patch("html_production_cli.produce") as run:
                producer.main()
            run.assert_called_once_with(
                root, output, capacity, "h" * 64, manifest,
                reference_parent_wrapper=wrapper,
                reference_parent_wrapper_sha256="i" * 64,
            )

    def test_reference_parent_loader_failure_happens_before_measurements(self) -> None:
        initial: gate.JsonObject = {"head": "a" * 40, "files": [], "inventoryDigest": "b" * 64}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            wrapper = root / "reference-parent-wrapper.json"
            with patch.object(platform, "system", return_value="Darwin"), \
                 patch.object(platform, "machine", return_value="arm64"), \
                 patch.object(load_validation, "require_html_owner_cpu_observer_sources"), \
                 patch("html_production_select_conditions._make_git_query", return_value=lambda *_args: ""), \
                 patch("html_production_validate_sources.source", return_value=initial), \
                 patch("html_production_select_conditions.load_catalog_conditions",
                              return_value=(None, None, None, None)), \
                 patch("html_production_select_reference.load_reference_parent",
                              side_effect=ValueError("reference parent rejected")), \
                 patch("html_production_select_reference._measurement_command") as command:
                with self.assertRaisesRegex(ValueError, "reference parent rejected"):
                    producer.produce(
                        root, root / "tmp/evidence", root / "capacity.json", "j" * 64,
                        root / "catalog.json", reference_parent_wrapper=wrapper,
                        reference_parent_wrapper_sha256="k" * 64,
                    )
            command.assert_not_called()

    def test_retained_reference_admits_current_owner_lock_before_measurement(self) -> None:
        initial: gate.JsonObject = {"head": "a" * 40, "files": [], "inventoryDigest": "b" * 64}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            wrapper = root / "reference-parent-wrapper.json"
            wrapper.write_text("{}")
            wrapper_sha = gate.sha256(wrapper)
            proof = Mock(frozen_binary_path=root / "retained-worker", binary_sha256="c" * 64)
            pin = {"path": str(wrapper), "sha256": wrapper_sha}
            with (
                patch.object(platform, "system", return_value="Darwin"),
                patch.object(platform, "machine", return_value="arm64"),
                patch.object(load_validation, "require_html_owner_cpu_observer_sources"),
                patch("html_production_select_conditions._make_git_query", return_value=lambda *_args: ""),
                patch("html_production_validate_sources.source", return_value=initial),
                patch("html_production_select_conditions.load_catalog_conditions", return_value=(None, None, None, None)),
                patch("html_production_select_reference.load_reference_parent", return_value=(proof, {}, pin, [])),
                patch("html_production_select_reference._validate_planned_executable"),
                patch("html_production_select_reference._fresh_owner_harness_lock",
                             side_effect=ValueError("reached owner lock admission")) as admit,
                patch("html_production_select_reference._measurement_command") as measurement,
            ):
                with self.assertRaisesRegex(ValueError, "reached owner lock admission"):
                    producer.produce(
                        root, root / "tmp/evidence", catalog_manifest_path=root / "catalog.json",
                        reference_parent_wrapper=wrapper, reference_parent_wrapper_sha256=wrapper_sha,
                    )
                admit.assert_called_once_with(root)
                measurement.assert_not_called()
