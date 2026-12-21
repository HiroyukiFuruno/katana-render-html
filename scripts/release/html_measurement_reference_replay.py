from __future__ import annotations

import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import cast
from unittest.mock import patch

import html_performance_reference as reference
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_catalog import CatalogFixture


class ReferenceReplayTest(CatalogFixture):
    def test_resume_worker_roles_accept_two_layer_authenticated_transport_only(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            original = root / "original-worker"
            original.write_bytes(b"baseline-worker")
            frozen: typed_producer.FilePin = {"path": str(original), "sha256": gate.sha256(original)}
            first = root / "history-bundle"
            producer.write_transport_bundle(first, "a" * 40, [frozen], [])
            first_bundle = gate.Bundle(first)
            physical = first_bundle.file(frozen)
            worker: gate.JsonObject = {"path": str(physical), "sha256": frozen["sha256"]}
            parent = reference.ReferenceParentProof(
                reference.REFERENCE_ROLE, "candidate", "a" * 40, "a" * 64,
                frozen["sha256"], gate.LOCK_SHA, "b" * 64, "c" * 64, "d" * 64,
                (reference.FilePin(frozen["path"], frozen["sha256"]),), root / "build", physical,
                transport_sources=((frozen["path"], physical),))
            baseline_artifact = producer.write(root / "baseline.json", {"frozenBinary": frozen})
            candidate_file = root / "candidate"
            candidate_file.write_bytes(b"candidate-worker")
            candidate: typed_producer.FilePin = {"path": str(candidate_file), "sha256": gate.sha256(candidate_file)}
            candidate_artifact = producer.write(root / "candidate.json", {"frozenBinary": candidate})
            second = root / "measurement-bundle"
            producer.write_transport_bundle(second, "a" * 40,
                [frozen, cast(typed_producer.FilePin, worker), candidate, baseline_artifact, candidate_artifact], [],
                source_paths={frozen["path"]: physical})
            bundle = gate.Bundle(second)
            self.assertNotEqual(str(physical), str(bundle.file(frozen)))
            baseline: typed_producer.ArmPin = {"binary_sha256": frozen["sha256"],
                "source_snapshot_sha256": "a" * 64, "lock_sha256": gate.LOCK_SHA,
                "build_artifact_ref": baseline_artifact}
            candidate_arm: typed_producer.ArmPin = {**baseline, "binary_sha256": candidate["sha256"],
                                                    "build_artifact_ref": candidate_artifact}
            arms = {gate.DEFAULT_BASELINE_ARM_ID: baseline, "candidate": candidate_arm}
            expected: gate.JsonObject = {"arms": arms}
            receipt: gate.JsonObject = {"buildArtifacts": {"baseline": baseline_artifact,
                                                            "candidate": candidate_artifact}}
            context: gate.JsonObject = {"systemWorkers": {"baseline": {"worker": worker},
                "candidate": {"worker": candidate}}, "epochOrigin": {"artifact": candidate_artifact}}
            producer._validate_resume_worker_roles(bundle, receipt, expected, arms, context, parent)
            alias = root / "same-bytes-alias"
            alias.write_bytes(b"baseline-worker")
            workers = gate._object(context["systemWorkers"], "workers")
            workers["baseline"] = {"worker": {"path": str(alias), "sha256": frozen["sha256"]}}
            with self.assertRaises(ValueError):
                producer._validate_resume_worker_roles(bundle, receipt, expected, arms, context, parent)
            workers["baseline"] = {"worker": candidate}
            with self.assertRaises(ValueError):
                producer._validate_resume_worker_roles(bundle, receipt, expected, arms, context, parent)
            workers["baseline"] = {"worker": worker}
            bundle.file(frozen).write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                producer._validate_resume_worker_roles(bundle, receipt, expected, arms, context, parent)

    def test_reference_parent_loader_forwards_query_and_all_dependency_refs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            wrapper = root / "wrapper.json"
            build = root / "build.json"
            binary = root / "binary"
            dependency = root / "dependency.raw"
            wrapper.write_text("{}")
            build.write_text("{}")
            binary.write_bytes(b"binary")
            dependency.write_bytes(b"dependency")
            proof = reference.ReferenceParentProof(
                reference.REFERENCE_ROLE, "candidate", "3" * 40,
                "a" * 64, gate.sha256(binary), gate.LOCK_SHA,
                "d" * 64, gate.sha256(build), gate.sha256(wrapper),
                (reference.FilePin(str(dependency), gate.sha256(dependency)),),
                build, binary,
            )

            def query(root: Path, args: Sequence[str], input_bytes: bytes | None,
                      text: bool) -> str:
                if root != Path(temporary).resolve() or input_bytes is not None or not text:
                    raise ValueError("unexpected Git query context")
                if tuple(args) == ("rev-parse", "HEAD"):
                    return "3" * 40
                if tuple(args) == ("ls-tree", "--name-only", "3" * 40, "--", reference.HISTORY_PATH):
                    return ""
                raise ValueError("unexpected Git query")

            with patch.object(reference, "load_reference_parent_proof",
                              return_value=proof) as loader:
                _, contract, _, refs = producer.load_reference_parent(
                    root, wrapper, gate.sha256(wrapper), git_query=query,
                )
            self.assertIsNotNone(loader.call_args.kwargs["git_query"])
            self.assertEqual(contract["dependencyRefs"],
                             [{"path": str(dependency), "sha256": gate.sha256(dependency)}])
            self.assertEqual({pin["path"] for pin in refs},
                             {str(wrapper), str(dependency)})
