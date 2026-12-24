"""Strict Cargo.lock parsing and dependency graph construction."""
from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping

PackageId = tuple[str, str, str | None]
PackageRecord = tuple[str | None, tuple[PackageId, ...]]
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def _package_id(record: Mapping[str, object]) -> PackageId:
    name, version = record.get("name"), record.get("version")
    source = record.get("source")
    if (not isinstance(name, str) or not name or not isinstance(version, str) or not version
            or (source is not None and (not isinstance(source, str) or not source))):
        raise ValueError("Cargo.lock package identity is invalid")
    checksum = record.get("checksum")
    if checksum is not None and (not isinstance(checksum, str) or not _SHA256.fullmatch(checksum)):
        raise ValueError("Cargo.lock package checksum is invalid")
    if source is not None and source.startswith("registry+") and checksum is None:
        raise ValueError("Cargo.lock registry package checksum is missing")
    return name, version, source


def _dependency_ref(value: object) -> tuple[str, str | None, str | None]:
    if not isinstance(value, str) or not value:
        raise ValueError("Cargo.lock dependency reference is invalid")
    parts = value.split()
    if len(parts) == 1:
        return parts[0], None, None
    if len(parts) == 2 and parts[1].startswith("(") and parts[1].endswith(")"):
        return parts[0], None, parts[1][1:-1]
    if len(parts) == 2 and parts[1][0].isdigit():
        return parts[0], parts[1], None
    if (len(parts) == 3 and parts[1][0].isdigit()
            and parts[2].startswith("(") and parts[2].endswith(")")):
        return parts[0], parts[1], parts[2][1:-1]
    raise ValueError("Cargo.lock dependency reference is ambiguous")


def raw_packages(lock_bytes: bytes) -> dict[PackageId, tuple[str | None, list[object]]]:
    try:
        document = tomllib.loads(lock_bytes.decode("utf8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ValueError("Cargo.lock is not valid UTF-8 TOML") from error
    if document.get("version") not in (3, 4):
        raise ValueError("Cargo.lock format version is unsupported")
    packages = document.get("package")
    if not isinstance(packages, list) or not packages:
        raise ValueError("Cargo.lock package table is missing")
    raw: dict[PackageId, tuple[str | None, list[object]]] = {}
    versions: set[tuple[str, str]] = set()
    for package in packages:
        if not isinstance(package, dict):
            raise ValueError("Cargo.lock package record is invalid")
        identity = _package_id(package)
        version_key = identity[0], identity[1]
        if version_key in versions:
            raise ValueError("Cargo.lock has multiple identities for one package version")
        versions.add(version_key)
        checksum_value = package.get("checksum")
        if checksum_value is not None and not isinstance(checksum_value, str):
            raise ValueError("Cargo.lock package checksum is invalid")
        checksum: str | None = checksum_value
        dependencies = package.get("dependencies", [])
        if not isinstance(dependencies, list):
            raise ValueError("Cargo.lock dependencies must be an array")
        if identity in raw:
            raise ValueError("Cargo.lock has duplicate package identities")
        raw[identity] = (checksum, dependencies)
    return raw


def _name_index(raw: Mapping[PackageId, object]) -> dict[str, list[PackageId]]:
    by_name: dict[str, list[PackageId]] = {}
    for identity in raw:
        by_name.setdefault(identity[0], []).append(identity)
    return by_name


def _resolved_graph(
    raw: Mapping[PackageId, tuple[str | None, list[object]]],
    by_name: Mapping[str, list[PackageId]],
) -> dict[PackageId, PackageRecord]:
    graph: dict[PackageId, PackageRecord] = {}
    for identity, (checksum, references) in raw.items():
        edges: list[PackageId] = []
        for reference in references:
            name, version, source = _dependency_ref(reference)
            matches = [candidate for candidate in by_name.get(name, [])
                       if (version is None or candidate[1] == version)
                       and (source is None or candidate[2] == source)]
            if len(matches) != 1:
                raise ValueError("Cargo.lock dependency does not resolve uniquely: " + str(reference))
            edges.append(matches[0])
        if len(set(edges)) != len(edges):
            raise ValueError("Cargo.lock has duplicate dependency edges")
        graph[identity] = (checksum, tuple(sorted(edges)))
    return graph


def package_graph(lock_bytes: bytes) -> dict[PackageId, PackageRecord]:
    """Parse and resolve every package and dependency edge in Cargo.lock."""
    raw = raw_packages(lock_bytes)
    return _resolved_graph(raw, _name_index(raw))


def harness_graph(lock_bytes: bytes) -> tuple[dict[PackageId, PackageRecord], PackageId]:
    """Return the complete graph and the unique HTML performance harness identity."""
    graph = package_graph(lock_bytes)
    harnesses = [identity for identity in graph if identity[0] == "krr-html-performance-harness"]
    if len(harnesses) != 1:
        raise ValueError("Cargo.lock must contain one harness package identity")
    return graph, harnesses[0]
