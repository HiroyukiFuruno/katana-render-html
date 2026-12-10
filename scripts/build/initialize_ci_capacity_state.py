#!/usr/bin/env python3
"""Initialize the shared capacity state and bind the HTML performance report."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from shared_capacity import capacity_import_path, require_shared_module

with capacity_import_path() as shared:
    import cargo_capacity_guard_initialization as initialization
    import cargo_capacity_guard_records as records
    import cargo_capacity_guard_state as capacity_state

    for module in (initialization, records, capacity_state):
        require_shared_module(shared, module)

from cargo_capacity_guard_initialization import (
    _existing_state,
    _regular_or_absent,
    _validate_tmp,
    initialize,
)


def _protected_report_identity(report_path: Path) -> dict[str, object]:
    report_record = records.file_record(report_path)
    report_stat = report_path.stat()
    return records.protected_identity(
        {
            **report_record,
            "dev": report_stat.st_dev,
            "ino": report_stat.st_ino,
            "mode": report_stat.st_mode,
        }
    )


def _write_performance_binding(root: Path, state_path: Path,
                                protected_report: dict[str, object], *,
                                directory: Path | None = None) -> str:
    temporary = _validate_tmp(root)
    binding_directory = directory or temporary / "html-performance-capacity"
    if (not binding_directory.is_relative_to(temporary)
            or binding_directory.parent.resolve(strict=True) != binding_directory.parent):
        raise RuntimeError("capacity binding directory is not canonical repository temporary storage")
    binding_directory.mkdir()
    registry_path = binding_directory / "protected-refs.json"
    binding_path = binding_directory / "binding.json"
    registry = {
        "schema": "krr-protected-refs-successor-v1",
        "physicalRefCount": 1,
        "refs": [protected_report],
    }
    with registry_path.open("x", encoding="utf-8") as stream:
        json.dump(registry, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
    binding = {
        "schema": "krr-html-performance-capacity-binding-v1",
        "state": records.file_record(state_path),
        "protectedRegistry": records.file_record(registry_path),
    }
    with binding_path.open("x", encoding="utf-8") as stream:
        json.dump(binding, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
    digest = records.file_record(binding_path)["sha256"]
    if not isinstance(digest, str):
        raise RuntimeError("binding digest was not recorded")
    return digest


def _validate_catalog_report(root: Path, report: Path, catalog_root: Path) -> None:
    temporary = _validate_tmp(root)
    stage = temporary / "html-performance-stage90"
    if (not root.is_absolute() or ".." in root.parts or ".." in catalog_root.parts
            or catalog_root.parent != stage or catalog_root.name in ("", ".", "..")
            or report != catalog_root / "interaction/krr.json"):
        raise RuntimeError("interaction report must belong to one canonical stage90 run")
    for directory in (root, temporary, stage, catalog_root, catalog_root / "interaction"):
        if directory.is_symlink() or directory.resolve(strict=True) != directory:
            raise RuntimeError("interaction report directory must be canonical and not a symlink")
        if not directory.is_dir():
            raise RuntimeError("interaction report parent must be a directory")
    if not _regular_or_absent(report, "interaction report"):
        raise RuntimeError("interaction report is missing")


def write_html_performance_binding(root_argument: str, report_argument: Path, *,
                                   directory: Path | None = None,
                                   catalog_root: Path | None = None) -> str:
    root = Path(root_argument)
    expected_report = root / "tmp/html-interaction-suite/krr.json"
    if report_argument != expected_report:
        if catalog_root is None:
            raise RuntimeError("interaction report must be the producer's canonical current-run report")
        _validate_catalog_report(root, report_argument, catalog_root)
    state_path = root / capacity_state.REFERENCE_STATE_PATH
    if not _existing_state(state_path, root, root / "target"):
        raise RuntimeError("current-run capacity state is missing")
    return _write_performance_binding(root, state_path, _protected_report_identity(report_argument),
                                      directory=directory)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="canonical absolute repository root")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--repository-reference", action="store_true",
        help="initialize the current fixed reference for a local checkout",
    )
    mode.add_argument(
        "--interaction-report",
        type=Path,
        help="write a fresh binding for the exact producer interaction report",
    )
    parser.add_argument(
        "--binding-directory",
        type=Path,
        help="canonical directory for the performance binding (with --catalog-root)",
    )
    parser.add_argument(
        "--catalog-root",
        type=Path,
        help="canonical catalog root for a non-default interaction report",
    )
    args = parser.parse_args()
    custom_binding = args.binding_directory is not None or args.catalog_root is not None
    if custom_binding and args.interaction_report is None:
        parser.error("--binding-directory and --catalog-root require --interaction-report")
    if (args.binding_directory is None) != (args.catalog_root is None):
        parser.error("--binding-directory and --catalog-root must be provided together")
    try:
        message = (
            write_html_performance_binding(
                args.root,
                args.interaction_report,
                directory=args.binding_directory,
                catalog_root=args.catalog_root,
            )
            if args.interaction_report is not None
            else initialize(args.root, repository_reference=args.repository_reference)
        )
    except (OSError, RuntimeError, ValueError) as error:
        print(f"capacity state initialization failed: {error}", file=sys.stderr)
        return 1
    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
