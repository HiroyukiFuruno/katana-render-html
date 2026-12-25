from __future__ import annotations

from pathlib import PurePath, PurePosixPath, PureWindowsPath
from typing import NamedTuple, TypedDict

from html_verify_fields import CATALOG_SOURCE_SUFFIX
from html_verify_guard import require
from html_verify_json_fields import _text


class FilePin(TypedDict):
    path: str
    sha256: str


class CatalogBinaryRefs(NamedTuple):
    proof_ref: FilePin
    build_report_ref: FilePin
    binary_ref: FilePin
    current_build_report_ref: FilePin


def _logical_absolute_path(value: object, label: str) -> tuple[str, PurePath]:
    text = _text(value, label)
    windows = PureWindowsPath(text)
    if windows.is_absolute():
        require(str(windows) == text and ".." not in windows.parts,
                label + " must be a canonical absolute path")
        return text, windows
    posix = PurePosixPath(text)
    require(posix.is_absolute() and not text.startswith("//")
            and posix.as_posix() == text and ".." not in posix.parts,
            label + " must be a canonical absolute path")
    return text, posix


def _catalog_source_target(catalog_path: str, windows: bool) -> PurePath:
    catalog: PurePath = PureWindowsPath(catalog_path) if windows else PurePosixPath(catalog_path)
    parts = catalog.parts
    expected = (tuple(part.casefold() for part in CATALOG_SOURCE_SUFFIX)
                if windows else CATALOG_SOURCE_SUFFIX)
    actual = (tuple(part.casefold() for part in parts[-len(CATALOG_SOURCE_SUFFIX):])
              if windows else parts[-len(CATALOG_SOURCE_SUFFIX):])
    require(actual == expected, "catalog path cannot identify its source repository root")
    prefix = parts[:-len(CATALOG_SOURCE_SUFFIX)]
    target = PureWindowsPath(*prefix, "target") if windows else PurePosixPath(*prefix, "target")
    return target
