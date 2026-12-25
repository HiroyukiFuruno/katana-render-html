from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path

import html_performance_reference as reference_domain
from html_verify_capacity import _cargo_capacity_guard
from html_verify_contract_constants import HARNESS_ROOT
from html_verify_fields import GitQuery, JsonObject
from html_verify_git import git
from html_verify_guard import digest, require
from html_verify_json_fields import _text


def _canonical_build_file(value: object, label: str) -> Path:
    path = Path(_text(value, label))
    require(path.is_absolute() and path.resolve() == path and not path.is_symlink()
            and path.is_file(), label + " must be a canonical regular file")
    return path


def _canonical_build_path(value: object, label: str) -> Path:
    path = Path(_text(value, label))
    require(path.is_absolute() and str(path) == value, label + " must be a canonical absolute path")
    return path


def _validate_build_environment(proof: JsonObject, root: Path, harness: Path, cargo: Path,
                                environment: Mapping[str, str]) -> list[Path]:
    recorded_sha = _text(proof.get("buildEnvironmentSha256"), "build environment SHA")
    digest(recorded_sha)
    capacity = _cargo_capacity_guard()
    capacity.validate_build_selection(harness, environment)
    capacity.validate_build_executable(root, [str(cargo), "build"], environment)
    return capacity.cargo_configuration_paths(harness, environment)


def selected_historical_lock(root: Path, selection: reference_domain.ActiveReference, *,
                             git_query: GitQuery | None = None) -> tuple[bytes, str]:
    if not isinstance(selection, reference_domain.ActiveReference):
        raise ValueError("unapproved historical reference")
    checksum = selection.build_pins["lockSha256"]
    raw = git(root, "show", selection.source_head + ":" + HARNESS_ROOT + "Cargo.lock",
              git_query=git_query).encode("utf8")
    require(hashlib.sha256(raw).hexdigest() == checksum, "historical lock pin differs")
    return raw, checksum
