"""Inspect the workflow and composite action steps with the same parser."""
from __future__ import annotations

from pathlib import Path
from textwrap import indent

from shared_native_coverage import native_coverage_import_path, require_native_coverage_module

with native_coverage_import_path() as shared_release:
    import workflow_contract_layout as layout
    require_native_coverage_module(shared_release, layout)


def action(name: str) -> str:
    path = Path(__file__).resolve().parents[2] / ".github/actions" / name / "action.yml"
    body = path.read_text(encoding="utf8")
    if "  using: composite\n  steps:\n" not in body:
        raise ValueError("Expected composite action steps")
    return indent(body, "  ")
