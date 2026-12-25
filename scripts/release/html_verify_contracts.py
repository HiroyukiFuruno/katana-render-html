from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple, Protocol, TypedDict

from html_verify_fields import JsonObject, SourceRecords


class SharedCurrentSource(NamedTuple):
    root: Path
    head: str
    records: SourceRecords
    origin: Path


class SourceContract(TypedDict):
    head: str
    source: SourceRecords
    snapshot: str


class MemoryPolicyKwargs(TypedDict, total=False):
    memory_policy_version: str


def _memory_policy_kwargs(version: str | None) -> MemoryPolicyKwargs:
    return {"memory_policy_version": version} if version is not None else {}


class SourceEpochV3Validation(NamedTuple):
    """Context pins and projections authenticated by the v3 caller."""
    fixed_context_sha256: str
    before_context_sha256: str
    end_context_sha256: str
    fixed_projection: JsonObject
    before_projection: JsonObject
    end_projection: JsonObject


class ExpectedBuild(NamedTuple):
    harness: JsonObject
    runtime: JsonObject
    arm: str


class RustTool(NamedTuple):
    launcher: Path
    dispatcher: Path
    executable: Path
    resolution_argv: tuple[str, ...]


class RustupQuery(Protocol):
    def __call__(self, argv: Sequence[str], cwd: Path, environment: Mapping[str, str]) -> str: ...
