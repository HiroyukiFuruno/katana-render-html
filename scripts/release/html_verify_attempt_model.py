from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from html_verify_fields import JsonObject


class AttemptRecord(NamedTuple):
    expected: JsonObject
    result: JsonObject
    manifest: JsonObject
    source_pair: JsonObject
    provenance: JsonObject
    root: Path
    is_v3: bool
    before: JsonObject


class AttemptInputs(NamedTuple):
    plan: JsonObject
    binaries: dict[str, JsonObject]
    context: dict[str, JsonObject]


class WorkerReports(NamedTuple):
    paths: list[Path]
    candidate: list[JsonObject]
    fixed_rows: JsonObject | None
    non_comparable: bool
    failure: JsonObject | None
    fragment: str | None
