from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

JsonObject = dict[str, object]
SourceRecords = dict[str, tuple[str, int]]
CATALOG_SOURCE_SUFFIX = ("tests", "fixtures", "html", "feature-catalog.json")

class GitQuery(Protocol):
    def __call__(self, root: Path, args: Sequence[str], input_bytes: bytes | None,
                 text: bool) -> str | bytes: ...


class FileReader(Protocol):
    def file(self, reference: object) -> Path: ...
    def json(self, reference: object) -> JsonObject: ...
