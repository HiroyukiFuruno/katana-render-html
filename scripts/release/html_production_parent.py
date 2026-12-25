from __future__ import annotations

from pathlib import Path

import html_performance_reference as reference
import verify_html_performance_evidence as gate
from html_production_pins import FilePin, _pinned_file
from html_production_receipts import _receipt_file_pin


def load_reference_parent(
    root: Path, wrapper: Path, wrapper_sha256: str, *,
    git_query: gate.GitQuery | None = None,
) -> tuple[reference.ReferenceParentProof, gate.JsonObject, FilePin, list[FilePin]]:
    wrapper = wrapper.resolve()
    _pinned_file(wrapper, wrapper_sha256)

    def query(path: Path, args: tuple[str, ...]) -> str:
        return gate.git(path, *args, git_query=git_query)
    head = gate.git(root, "rev-parse", "HEAD", git_query=git_query).strip()
    selection = reference.active_reference_at_commit(root, head, query, allow_legacy_missing=True)
    if selection is None:
        proof = reference.load_reference_parent_proof(wrapper, root, git_query=query)
    else:
        wrapper_data = gate.read_json(wrapper)
        manifest_pin = _receipt_file_pin(wrapper_data.get("sourceBundleManifest"), "source bundle manifest")
        manifest_path = Path(manifest_pin["path"])
        gate.require(manifest_path.name == "bundle.json", "historical bundle manifest path differs")
        original = gate.Bundle(manifest_path.parent)

        class OriginalReader:
            def file(self, value: object) -> Path:
                pin = gate._object(value, "historical source pin")
                if pin == manifest_pin:
                    return manifest_path
                return original.file(pin)

            def json(self, value: object) -> gate.JsonObject:
                return gate.read_json(self.file(value))

        historical = gate.HistoricalBuildReader(OriginalReader(), manifest_pin, selection)

        def resolve(value: object, label: str) -> Path:
            if label in {"source bundle manifest", "verifier stdout"}:
                pin = _receipt_file_pin(value, label)
                return Path(pin["path"])
            return historical.file(value)

        def validate(value: object, selected: reference.ActiveReference) -> gate.JsonObject:
            return gate._validate_build_proof(historical, root, value, "candidate",
                                              git_query=git_query, historical_reference=selected)

        proof = reference.load_history_reference_proof(wrapper, selection, file_resolver=resolve,
                                                        validate_build=validate)
        extra = tuple(reference.FilePin(path, checksum) for path, checksum in historical.used.items())
        sources = tuple((path, original.file({"path": path, "sha256": checksum}))
                        for path, checksum in historical.used.items())
        proof = proof._replace(dependency_refs=proof.dependency_refs + extra, transport_sources=sources)
    contract = reference.reference_parent_contract(proof)
    wrapper_pin: FilePin = {"path": str(wrapper), "sha256": proof.wrapper_sha256}
    contract["wrapperRef"] = wrapper_pin
    refs: list[FilePin] = [wrapper_pin]
    for pin in proof.dependency_refs:
        refs.append({"path": pin.logical_path, "sha256": pin.sha256})
    return proof, contract, wrapper_pin, refs
