from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path, PureWindowsPath

from html_verify_bundle import Bundle
from html_verify_fields import JsonObject
from html_verify_file_identity import (
    CatalogBinaryRefs,
    FilePin,
    _catalog_source_target,
    _logical_absolute_path,
)
from html_verify_git import read_json, unique_object
from html_verify_guard import digest, require
from html_verify_json_fields import _object, _text


def validate_catalog_binary_proof(
    manifest: Mapping[str, object], read_file: Callable[[FilePin], Path],
) -> CatalogBinaryRefs:
    require(manifest.get("schema") == "krr-html84-catalog-captures-v2",
            "catalog capture manifest schema differs")
    binary_path, binary = _logical_absolute_path(
        manifest.get("binaryPath"), "catalog frozen binary path",
    )
    binary_sha = _text(manifest.get("binarySha256"), "catalog frozen binary SHA")
    digest(binary_sha)
    catalog_path, catalog = _logical_absolute_path(
        manifest.get("catalogPath"), "catalog feature catalog path",
    )
    require(isinstance(binary, PureWindowsPath) == isinstance(catalog, PureWindowsPath),
            "catalog binary and feature catalog path platforms differ")
    source_target = _catalog_source_target(catalog_path, isinstance(catalog, PureWindowsPath))
    require(not binary.is_relative_to(source_target),
            "catalog frozen binary must be canonical and outside target")
    proof_ref = _object(manifest.get("binaryProof"), "catalog binary proof reference")
    require(set(proof_ref) == {"path", "sha256"}, "catalog binary proof reference fields differ")
    proof_path, _ = _logical_absolute_path(proof_ref["path"], "catalog binary proof path")
    proof_sha = _text(proof_ref["sha256"], "catalog binary proof SHA")
    digest(proof_sha)
    normalized_proof_ref: FilePin = {"path": proof_path, "sha256": proof_sha}
    proof = read_json(read_file(normalized_proof_ref))
    require(set(proof) == {"schema", "buildReport", "buildReportSha256", "source", "path", "sha256"}
            and proof.get("schema") == "krr-html84-capture-binary-v1",
            "catalog binary proof schema/fields differ")
    report_path, _ = _logical_absolute_path(proof["buildReport"], "catalog Cargo build report path")
    report_sha = _text(proof["buildReportSha256"], "catalog Cargo build report SHA")
    _logical_absolute_path(proof["source"], "catalog Cargo selected executable")
    proven_path, _ = _logical_absolute_path(proof["path"], "catalog frozen binary proof path")
    proven_sha = _text(proof["sha256"], "catalog frozen binary proof SHA")
    digest(report_sha)
    digest(proven_sha)
    require(proven_path == binary_path and proven_sha == binary_sha,
            "catalog binary proof does not bind the manifest binary")
    report_ref: FilePin = {"path": report_path, "sha256": report_sha}
    binary_ref: FilePin = {"path": binary_path, "sha256": binary_sha}
    read_file(report_ref)
    read_file(binary_ref)
    current = _object(manifest.get("currentBuild"), "catalog current build proof")
    require(set(current) == {"path", "sha256", "source", "binarySha256"},
            "catalog current build proof fields differ")
    current_path, _ = _logical_absolute_path(current["path"], "catalog current build report path")
    current_sha = _text(current["sha256"], "catalog current build report SHA")
    _logical_absolute_path(current["source"], "catalog current selected executable")
    current_binary_sha = _text(current["binarySha256"], "catalog current binary SHA")
    digest(current_sha)
    digest(current_binary_sha)
    require(current_binary_sha == binary_sha,
            "catalog current build proof does not bind the captured binary")
    current_build_report_ref: FilePin = {"path": current_path, "sha256": current_sha}
    read_file(current_build_report_ref)
    return CatalogBinaryRefs(normalized_proof_ref, report_ref, binary_ref,
                             current_build_report_ref)


def validate_catalog_binary_closure(
    root: Path, bundle: Bundle, manifest_ref: JsonObject, refs: CatalogBinaryRefs,
) -> JsonObject:
    closure = [manifest_ref, refs.proof_ref, refs.build_report_ref,
               refs.binary_ref, refs.current_build_report_ref]
    transported: dict[str, JsonObject] = {}
    for value in closure:
        pin = _object(value, "catalog binary closure file reference")
        logical_path = _text(pin.get("path"), "catalog binary logical path")
        checksum = _text(pin.get("sha256"), "catalog binary logical SHA")
        digest(checksum)
        payload = bundle.file(pin)
        require(payload.is_file() and payload.resolve() == payload and not payload.is_symlink(),
                "catalog binary closure payload is not a canonical regular file")
        row: JsonObject = {"path": logical_path, "sha256": checksum, "payloadPath": str(payload)}
        prior = transported.get(logical_path)
        require(prior is None or prior == row,
                "catalog binary closure logical path has conflicting payloads")
        transported[logical_path] = row
    require(4 <= len(transported) <= 5,
            "catalog binary closure must contain four or five unique files")
    request: JsonObject = {
        "schema": "krr-html84-binary-closure-request-v1",
        "manifest": {"path": manifest_ref["path"], "sha256": manifest_ref["sha256"]},
        "files": list(transported.values()),
    }
    encoded_request = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    request_sha = hashlib.sha256(encoded_request).hexdigest()
    with tempfile.TemporaryDirectory(prefix="krr-html-binary-closure-") as directory:
        request_path = Path(directory).resolve(strict=True) / "request.json"
        with request_path.open("xb") as stream:
            stream.write(encoded_request)
        argv = ["bun", "run", "scripts/html/fidelity-acceptance-cli.ts",
                "catalog-stage90-validate-binary-closure", str(request_path)]
        completed = subprocess.run(argv, cwd=root, check=False, capture_output=True)
    require(completed.returncode == 0,
            "strict TypeScript catalog binary closure validation failed")
    result = _object(json.loads(completed.stdout, object_pairs_hook=unique_object),
                     "strict TypeScript catalog binary closure result")
    require(set(result) == {"schema", "requestSha256", "manifest"}
            and result.get("schema") == "krr-html84-binary-closure-result-v1"
            and result.get("requestSha256") == request_sha
            and result.get("manifest") == request["manifest"],
            "strict TypeScript catalog binary closure binding differs")
    return result
