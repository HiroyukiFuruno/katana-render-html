from __future__ import annotations

import os
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import produce_html_performance_evidence as producer
from html_measurement_retained_fixture import RetainedFixture


class RetainedOutputTest(RetainedFixture):
    def test_default_cli_retains_locally_and_preserves_ci_artifact_path(self) -> None:
        argv = ["produce", "--repo", str(self.root), "--catalog-plan", str(self.root / "catalog")]
        with (patch.object(sys, "argv", argv),
              patch("html_production_cli.candidate_build_locks", return_value=nullcontext()),
              patch("html_production_cli.produce") as produce):
            with patch.dict(os.environ, {}, clear=True):
                producer.main()
                self.assertTrue(produce.call_args.args[1].is_relative_to(self.namespace))
                self.assertEqual(list(self.namespace.iterdir()), [])
            with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}, clear=True):
                producer.main()
                self.assertEqual(produce.call_args.args[1], Path("tmp/html-performance-producer").resolve())
