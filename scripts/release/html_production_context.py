from __future__ import annotations

import os
import platform
from collections.abc import Sequence
from pathlib import Path
from typing import overload

import html_performance_inventory as inventory_ops
import verify_html_performance_evidence as gate
from html_production_commands import command
from html_production_epoch_context import _epoch_context
from html_production_inventory import file_state, inventory
from html_production_process_contract import _environment_sha256
from html_production_provenance_types import (
    ContextSnapshot,
    EpochContextSnapshot,
    FixedEpochContextInput,
)
from html_production_source import source


@overload
def context(root: Path, target: Path, input_paths: Sequence[Path], log_directory: Path, *,
            git_query: gate.GitQuery | None = None,
            digest_cache: inventory_ops.DigestCache | None = None,
            epoch_origin: None = None) -> ContextSnapshot: ...


@overload
def context(root: Path, target: Path, input_paths: Sequence[Path], log_directory: Path, *,
            git_query: gate.GitQuery | None = None,
            digest_cache: inventory_ops.DigestCache | None = None,
            epoch_origin: FixedEpochContextInput) -> EpochContextSnapshot: ...


def context(root: Path, target: Path, input_paths: Sequence[Path], log_directory: Path,
            *, git_query: gate.GitQuery | None = None,
            digest_cache: inventory_ops.DigestCache | None = None,
            epoch_origin: FixedEpochContextInput | None = None) -> ContextSnapshot | EpochContextSnapshot:
    if epoch_origin is not None:
        return _epoch_context(root, target, input_paths, log_directory, epoch_origin,
                              git_query=git_query, digest_cache=digest_cache)
    cargo_home = Path(os.environ.get("CARGO_HOME", str(Path.home() / ".cargo"))).resolve()
    registry = inventory(cargo_home / "registry", digest_cache=digest_cache)
    cache = inventory(target, digest_cache=digest_cache)
    scope = {"registry": str(cargo_home / "registry"), "target": str(target)}
    return {"source": source(root, git_query=git_query), "inputs": [file_state(p) for p in input_paths], "registry": registry, "cache": cache, "cacheUnion": {"registry": registry, "target": cache}, "scope": scope, "config": [file_state(p) for p in (root / ".cargo/config.toml", root / ".cargo/config", cargo_home / "config.toml", cargo_home / "config")], "preference": file_state(Path.home() / ".CFUserTextEncoding"), "toolContext": {"rustc": command(["rustc", "-vV"], text=True, role="tool-query", log_directory=log_directory), "cargo": command(["cargo", "-vV"], text=True, role="tool-query", log_directory=log_directory), "platform": platform.platform(), "cpuCount": os.cpu_count(), "environmentSha256": _environment_sha256(os.environ)}}
