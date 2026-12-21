from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import html_performance_reference as reference
import verify_html_performance_evidence as gate
from html_production_capacity_api import require_capacity_sources


class BuildSource(NamedTuple):
    source_root: Path
    records: gate.SourceRecords
    historical_lock: tuple[bytes, str] | None
    owner_lock: tuple[bytes, str] | None
    lock_sha: str
    validate: Callable[[str], None]


def authenticate_build_source(
    root: Path, harness: Path, arm: str, source_records: gate.SourceRecords,
    historical_source: tuple[Path, reference.ActiveReference] | None, git_query: gate.GitQuery | None,
    owner_lock: tuple[bytes, str] | None,
) -> BuildSource:
    historical_lock: tuple[bytes, str] | None = None
    if historical_source is None:
        source_root, build_records = root, source_records
    else:
        from html_performance_source_materialization import verify_selected_source
        source_root, selection = historical_source
        gate.require(arm == "candidate" and git_query is not None, "historical build source differs")
        build_records = verify_selected_source(root, source_root, selection, git_query=git_query)
        historical_lock = gate.selected_historical_lock(root, selection, git_query=git_query)
    lock_path = root / gate.HARNESS_ROOT / "Cargo.lock"
    if owner_lock is not None:
        owner_lock_bytes, owner_lock_sha256 = owner_lock
        gate.require(lock_path.read_bytes() == owner_lock_bytes
                     and gate.sha256(lock_path) == owner_lock_sha256,
                     "owner harness lock differs")
    else:
        owner_lock_sha256 = None
    gate.require(harness == source_root / gate.HARNESS_ROOT
                 and gate.sha256(lock_path) == (owner_lock_sha256 or gate.LOCK_SHA),
                 "common lock pin differs")
    required = [(root / "scripts/build/cargo_capacity_guard.py", root, source_records),
                (root / "scripts/build/shared_capacity.py", root, source_records),
                (root / "bun.lock", root, source_records),
                (harness / "Cargo.toml", source_root, build_records),
                (harness / "Cargo.lock", source_root, build_records),
                (harness / "src/main.rs", source_root, build_records),
                (source_root / "Cargo.toml", source_root, build_records)]
    if historical_source is not None:
        required.append((root / gate.HARNESS_ROOT / "Cargo.lock", root, source_records))
    def validate_required(message: str) -> None:
        require_capacity_sources()
        for path, owner, records in required:
            relative = str(path.relative_to(owner))
            gate.require(not path.is_symlink() and path.resolve() == path and relative in records
                         and records[relative] == (gate.sha256(path), path.stat().st_size), message)
    validate_required("capacity/manifest source binding differs")
    # The controller can use the split lock while the reference is rebuilt from its original lock.
    build_owner_lock = owner_lock if historical_lock is None else None
    expected_lock_sha = (historical_lock[1] if historical_lock is not None
                         else owner_lock_sha256 or gate.LOCK_SHA)
    gate.require(gate.sha256(harness / "Cargo.lock") == expected_lock_sha, "common lock pin differs")
    return BuildSource(source_root, build_records, historical_lock, build_owner_lock,
                       expected_lock_sha, validate_required)
