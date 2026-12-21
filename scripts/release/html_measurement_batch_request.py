from __future__ import annotations

import platform
import sys
import tempfile
from pathlib import Path
from typing import cast
from unittest.mock import patch

import html_performance_host_load_validation as load_validation
import produce_html_performance_evidence as producer
from html_measurement_fixture_catalog import CatalogFixture


class BatchRequestTest(CatalogFixture):
    def test_unknown_condition_fails_before_source_capture_and_build(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            row = cast(producer.CatalogCondition, {"condition_id": "known"})
            with (patch.object(platform, "system", return_value="Darwin"),
                  patch.object(platform, "machine", return_value="arm64"),
                  patch.object(load_validation, "require_html_owner_cpu_observer_sources"),
                  patch("html_production_select_conditions.load_catalog_conditions", return_value=([row], None, None, None)),
                  patch("html_production_validate_sources.source") as source,
                  patch("html_production_prepare_builds.guarded_arm_build") as build):
                with self.assertRaisesRegex(ValueError, "not in the catalog"):
                    producer.produce(root, root / "tmp/evidence", catalog_manifest_path=root / "catalog",
                                     condition_ids=["missing"])
            source.assert_not_called()
            build.assert_not_called()
            self.assertFalse((root / "tmp/evidence").exists())

    def test_batch_cli_forwards_max_conditions_without_changing_catalog_contract(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            output = root / "tmp/evidence"
            capacity = root / "capacity.json"
            manifest = root / "catalog-stage90-captures.json"
            with patch.object(sys, "argv", [
                "produce_html_performance_evidence.py", "--repo", str(root),
                "--output", str(output), "--capacity-binding", str(capacity),
                "--capacity-binding-sha256", "f" * 64, "--catalog-plan", str(manifest),
                "--max-conditions", "12",
            ]), patch("html_production_cli.produce") as run:
                producer.main()
            run.assert_called_once_with(root, output, capacity, "f" * 64, manifest,
                                        max_conditions=12)

    def test_batch_cli_forwards_closed_batch_resume(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            output = root / "tmp/resumed"
            capacity = root / "capacity.json"
            manifest = root / "catalog-stage90-captures.json"
            batch = root / "tmp/first-batch"
            with patch.object(sys, "argv", [
                "produce_html_performance_evidence.py", "--repo", str(root),
                "--output", str(output), "--capacity-binding", str(capacity),
                "--capacity-binding-sha256", "g" * 64, "--catalog-plan", str(manifest),
                "--resume-batch", str(batch),
            ]), patch("html_production_cli.produce") as run:
                producer.main()
            run.assert_called_once_with(root, output, capacity, "g" * 64, manifest,
                                        resume_batch=batch)
