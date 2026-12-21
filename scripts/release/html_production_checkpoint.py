from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from html_production_pins import FilePin
from html_production_worker_files import write_exclusive


def write_condition_checkpoint(
    folder: Path,
    expected: Mapping[str, object],
    result: Mapping[str, object],
    manifest: Mapping[str, object],
) -> FilePin:
    return write_exclusive(folder / "condition-checkpoint.json", {
        "schema": "krr-html-performance-condition-checkpoint-v1",
        "formalAccepted": False, "endpointValidated": False,
        "expected": dict(expected), "result": dict(result), "manifest": dict(manifest),
    })
