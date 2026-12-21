from __future__ import annotations

from pathlib import Path
from typing import cast
from unittest.mock import patch

import html_performance_reference as reference
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class EmptyResumeTest(BatchFixture):
    def test_empty_resume_build_validation_checks_arm_roles_and_identity(self) -> None:
        directory = self.root / "empty-build-validation"
        source = producer.write(directory / "source.json", {"head": "a" * 40})
        context = producer.write(directory / "context.json", {"inputs": []})
        artifacts = {role: producer.write(directory / f"{role}.json", {"role": role})
                     for role in ("baseline", "candidate")}
        bundle_path = directory / "bundle"
        producer.write_transport_bundle(bundle_path, "a" * 40, [source, context, *artifacts.values()], [])
        bundle = gate.Bundle(bundle_path)
        receipt: gate.JsonObject = {"source": {"before": source}, "contexts": {"before": context}}
        arms = cast(dict[str, typed_producer.ArmPin], {
            gate.DEFAULT_BASELINE_ARM_ID if role == "baseline" else role: {
                "binary_sha256": role, "source_snapshot_sha256": "snapshot",
                "lock_sha256": "lock", "build_artifact_ref": pin,
            } for role, pin in artifacts.items()
        })

        def validate_proof(_bundle: gate.Bundle, _root: Path, ref: object, role: str,
                           **_kwargs: object) -> gate.JsonObject:
            gate.require(ref == artifacts[role], "build role differs")
            return {"binarySha256": role, "sourceSnapshotSha256": "snapshot", "lockSha256": "lock"}

        with patch.object(reference, "active_reference_at_commit", return_value=None), \
             patch("html_verify_builds._validate_build_proof", side_effect=validate_proof):
            producer._validate_empty_resume_builds(bundle, self.root, receipt, arms, None, git_query=None)
            baseline = arms[gate.DEFAULT_BASELINE_ARM_ID]
            baseline["build_artifact_ref"] = artifacts["candidate"]
            with self.assertRaisesRegex(ValueError, "build role differs"):
                producer._validate_empty_resume_builds(bundle, self.root, receipt, arms, None, git_query=None)
            baseline["build_artifact_ref"] = artifacts["baseline"]
            baseline["binary_sha256"] = "tampered"
            with self.assertRaisesRegex(ValueError, "resume verified build identity differs"):
                producer._validate_empty_resume_builds(bundle, self.root, receipt, arms, None, git_query=None)
