from __future__ import annotations

import os
import platform
import tempfile
from pathlib import Path
from unittest.mock import ANY, Mock, patch

import html_performance_host_load_validation as load_validation
import html_performance_remote_evidence as remote_evidence
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
from html_measurement_fixture_catalog import CatalogFixture
from html_performance_memory_policy import CURRENT_ACCEPTANCE_POLICY_VERSION


class OriginTest(CatalogFixture):
    def test_new_fixed_epoch_authenticates_origin_without_a_resume_batch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            origin: typed_producer.FixedEpochContextInput = {
                "directory": root / "origin", "manifest_sha256": "a" * 64,
                "artifact_path": "candidate.json", "artifact_sha256": "b" * 64,
                "head": "c" * 40, "workers": {},
            }
            pins = ({"path": str(root / "catalog"), "sha256": "d" * 64},
                    {"path": str(root / "plan"), "sha256": "e" * 64})
            marker = ValueError("fixed origin authentication reached")
            with patch.object(platform, "system", return_value="Darwin"), \
                 patch.object(platform, "machine", return_value="arm64"), \
                 patch.object(load_validation, "require_html_owner_cpu_observer_sources"), \
                 patch("html_production_select_conditions.load_catalog_conditions", return_value=([], *pins, None)), \
                 patch.object(remote_evidence, "validate_fixed_epoch_candidate_origin", side_effect=marker) as verify, \
                 patch("html_production_select_conditions.load_closed_batch") as resume:
                with self.assertRaises(ValueError) as caught:
                    producer.produce(root, root / "tmp/output", catalog_manifest_path=root / "catalog",
                        reference_parent_wrapper=root / "baseline", reference_parent_wrapper_sha256="f" * 64,
                        fixed_epoch=origin)
            self.assertIs(caught.exception, marker)
            verify.assert_called_once()
            resume.assert_not_called()
            self.assertFalse((root / "tmp/output").exists())

    def test_new_fixed_epoch_requires_historical_baseline_before_measurement(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            origin: typed_producer.FixedEpochContextInput = {
                "directory": root / "origin", "manifest_sha256": "a" * 64,
                "artifact_path": "candidate.json", "artifact_sha256": "b" * 64,
                "head": "c" * 40, "workers": {},
            }
            with patch.object(platform, "system", return_value="Darwin"), \
                 patch.object(platform, "machine", return_value="arm64"), \
                 patch.object(load_validation, "require_html_owner_cpu_observer_sources"), \
                 patch("html_production_select_reference._measurement_command") as command:
                with self.assertRaisesRegex(ValueError, "verified baseline wrapper"):
                    producer.produce(root, root / "tmp/output", catalog_manifest_path=root / "catalog",
                                     fixed_epoch=origin)
            command.assert_not_called()

    def test_resume_and_origin_authentication_share_git_transaction(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            output = root / "tmp/output"
            batch = root / "tmp/closed"
            origin: typed_producer.FixedEpochContextInput = {
                "directory": root / "origin", "manifest_sha256": "a" * 64,
                "artifact_path": "candidate.json", "artifact_sha256": "b" * 64,
                "head": "c" * 40, "workers": {},
            }
            query = Mock()
            marker = ValueError("origin reached")
            initial_lock_value = "preserve-before-resume"
            with (patch.dict(os.environ, {"GIT_OPTIONAL_LOCKS": initial_lock_value}),
                  patch.object(platform, "system", return_value="Darwin"),
                  patch.object(platform, "machine", return_value="arm64"),
                  patch.object(load_validation, "require_html_owner_cpu_observer_sources"),
                  patch("html_production_select_conditions._make_git_query", return_value=query) as make_query,
                  patch("html_production_select_conditions.load_closed_batch", return_value=({}, Mock(), [])) as load,
                  patch("html_production_select_conditions._require_cpu_busy_resume"),
                  patch("html_production_select_conditions.load_catalog_conditions", return_value=([], None, None, None)),
                  patch.object(remote_evidence, "validate_fixed_epoch_candidate_origin", side_effect=marker) as verify):
                def authenticate(*_args: object, **_kwargs: object) -> tuple[dict[str, object], Mock, list[object]]:
                    self.assertEqual(os.environ["GIT_OPTIONAL_LOCKS"], initial_lock_value)
                    return {"completeConditionIds": []}, Mock(), []

                load.side_effect = authenticate
                with self.assertRaises(ValueError) as caught:
                    producer.produce(root, output, catalog_manifest_path=root / "catalog",
                                     resume_batch=batch, fixed_epoch=origin)
            self.assertIs(caught.exception, marker)
            make_query.assert_called_once_with(root / "tmp/output.lifecycle", scratch_root=root / "tmp")
            load.assert_called_once_with(batch.resolve(), root, fixed_epoch=origin, git_query=query,
                                     memory_policy_version=CURRENT_ACCEPTANCE_POLICY_VERSION,
                                         accepted_condition_ids_sink=ANY)
            self.assertIs(verify.call_args.kwargs["git_query"], query)
