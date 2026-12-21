from __future__ import annotations

import html_performance_reference as reference
import verify_html_performance_evidence as gate


def _validate_planned_executable(proof: gate.JsonObject, binary: gate.JsonObject, *,
                                 reference_proof: reference.ReferenceParentProof | None = None) -> None:
    frozen = proof.get("frozenBinary")
    if reference_proof is None or not reference_proof.transport_sources:
        gate.require(frozen == binary, "planned executable differs from its role proof")
        return
    pin = gate._object(frozen, "reference frozen binary")
    gate.require(set(pin) == {"path", "sha256"}, "reference frozen binary pin differs")
    logical = gate._text(pin.get("path"), "reference frozen binary path")
    checksum = reference._sha(pin.get("sha256"), "reference frozen binary SHA")
    mapped = [path for name, path in reference_proof.transport_sources if name == logical]
    gate.require(len(mapped) == 1 and mapped[0] == reference_proof.frozen_binary_path
                 and reference.FilePin(logical, checksum) in reference_proof.dependency_refs
                 and checksum == reference_proof.binary_sha256
                 and binary == {"path": str(mapped[0]), "sha256": checksum}
                 and mapped[0].is_file() and not mapped[0].is_symlink()
                 and gate.sha256(mapped[0]) == checksum,
                 "planned executable differs from its role proof")
