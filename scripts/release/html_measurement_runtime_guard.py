from __future__ import annotations

import platform
import subprocess
from unittest.mock import patch

import produce_html_performance_evidence as producer
from html_measurement_fixture_sync import RuntimeFixture


class RuntimeGuardTest(RuntimeFixture):
    def test_stale_runtime_check_propagates_before_output_build_or_measurement(self) -> None:
        check = ["just", "runtime-bundle-check"]
        failed = subprocess.CalledProcessError(31, check)
        with patch.object(platform, "system", return_value="Darwin"), \
             patch.object(platform, "machine", return_value="arm64"), \
             patch("html_production_validate_sources.source", return_value={"head": "initial"}) as source, \
             patch("html_production_select_reference._measurement_command", side_effect=failed) as run, \
             patch("html_production_select_reference.write") as write, \
             patch("html_production_select_conditions.command") as command:
            with self.assertRaises(subprocess.CalledProcessError) as caught:
                producer.produce(self.root, self.output, _allow_legacy_diagnostic=True)
            self.assertIs(caught.exception, failed)
            self.assertEqual(caught.exception.returncode, 31)
            run.assert_called_once_with(check, cwd=self.root, role="preflight",
                                        log_directory=self.output.parent / f"{self.output.name}.lifecycle")
            source.assert_called_once()
            self.assertEqual(source.call_args.args, (self.root,))
            self.assertTrue(callable(source.call_args.kwargs["git_query"]))
            write.assert_not_called()
            command.assert_not_called()
            self.assertFalse(self.output.exists())

    def test_source_change_during_successful_sync_check_rejects_inventory(self) -> None:
        check = ["just", "runtime-bundle-check"]
        with patch.object(platform, "system", return_value="Darwin"), \
             patch.object(platform, "machine", return_value="arm64"), \
             patch("html_production_validate_sources.source", side_effect=[{"head": "initial"}, {"head": "changed"}]) as source, \
             patch("html_production_select_reference._measurement_command", return_value=subprocess.CompletedProcess(check, 0)) as run, \
             patch("html_production_select_reference.write") as write, \
             patch("html_production_select_conditions.command") as command:
            with self.assertRaisesRegex(ValueError, "source changed during runtime bundle check"):
                producer.produce(self.root, self.output, _allow_legacy_diagnostic=True)
            run.assert_called_once_with(check, cwd=self.root, role="preflight",
                                        log_directory=self.output.parent / f"{self.output.name}.lifecycle")
            self.assertEqual(source.call_count, 2)
            write.assert_not_called()
            command.assert_not_called()
            self.assertFalse(self.output.exists())

    def test_lifecycle_failures_stop_before_capacity_or_endpoint(self) -> None:
        failures: tuple[BaseException, ...] = (
            subprocess.TimeoutExpired(["just", "runtime-bundle-check"], 120),
            InterruptedError("measurement interrupted"), RuntimeError("cleanup deadline"),
        )
        for failure in failures:
            with self.subTest(failure=failure), \
                    patch.object(platform, "system", return_value="Darwin"), \
                    patch.object(platform, "machine", return_value="arm64"), \
                    patch("html_production_validate_sources.source", return_value={"head": "unit source"}), \
                    patch("html_production_select_reference._measurement_command", side_effect=failure), \
                    patch("html_production_select_reference.load_capacity_binding") as capacity, \
                    patch("html_production_observe_start.context") as endpoint:
                with self.assertRaises(type(failure)) as caught:
                    producer.produce(self.root, self.output, _allow_legacy_diagnostic=True)
                self.assertIs(caught.exception, failure)
                capacity.assert_not_called()
                endpoint.assert_not_called()
                self.assertFalse(self.output.exists())
