from __future__ import annotations

import io
import platform
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import html_performance_host_load_validation as load_validation
import produce_html_performance_evidence as producer
from html_measurement_fixture_catalog import CatalogFixture


class ManifestRequestTest(CatalogFixture):
    def test_formal_cli_requires_catalog_before_calling_producer(self) -> None:
        with tempfile.TemporaryDirectory() as temporary, \
             patch.object(sys, "argv", [
                 "produce_html_performance_evidence.py",
                 "--repo", temporary,
                 "--output", str(Path(temporary) / "tmp/evidence"),
                 "--capacity-binding", str(Path(temporary) / "capacity.json"),
                 "--capacity-binding-sha256", "a" * 64,
             ]), \
             patch.object(sys, "stderr", io.StringIO()), \
             patch("html_production_cli.produce") as run:
            with self.assertRaises(SystemExit) as caught:
                producer.main()
        self.assertEqual(caught.exception.code, 2)
        run.assert_not_called()

    def test_producer_rejects_missing_catalog_before_preflight_or_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "tmp/evidence"
            with patch("html_production_select_reference._measurement_command") as run:
                with self.assertRaisesRegex(ValueError, "catalog capture manifest required"):
                    producer.produce(root, output)
            run.assert_not_called()
            self.assertFalse(output.exists())

    def test_cpu_observer_source_preflight_precedes_catalog_and_build(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            with (patch.object(platform, "system", return_value="Darwin"),
                  patch.object(platform, "machine", return_value="arm64"),
                  patch.object(load_validation, "require_html_owner_cpu_observer_sources",
                               side_effect=ValueError("CPU observer source differs")),
                  patch("html_production_select_conditions.load_catalog_conditions") as catalog,
                  patch("html_production_select_reference._measurement_command") as command):
                with self.assertRaisesRegex(ValueError, "CPU observer source differs"):
                    producer.produce(root, root / "tmp/evidence", catalog_manifest_path=root / "catalog.json")
            catalog.assert_not_called()
            command.assert_not_called()

    def test_formal_cli_forwards_catalog_manifest_to_producer(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root, output, capacity, manifest = self._catalog_cli_fixture(temporary)
            with patch.object(sys, "argv", self._catalog_cli_argv(
                root, output, capacity, manifest, "b" * 64,
            )), patch("html_production_cli.produce") as run:
                producer.main()
            run.assert_called_once_with(root.resolve(), output.resolve(), capacity,
                                        "b" * 64, manifest.resolve())

    def test_diagnostic_cli_forwards_catalog_manifest_without_formal_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root, output, capacity, manifest = self._catalog_cli_fixture(temporary)
            with patch.object(sys, "argv", self._catalog_cli_argv(
                root, output, capacity, manifest, "d" * 64, "--diagnostic-only",
            )), patch("html_production_cli.produce") as run:
                producer.main()
            run.assert_called_once_with(root, output, capacity, "d" * 64, manifest,
                                        _allow_catalog_diagnostic=True)
