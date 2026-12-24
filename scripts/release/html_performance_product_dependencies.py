"""Bind current measurement dependencies to the independently resolved HTML crate."""
from __future__ import annotations

import re
from collections.abc import Mapping

from html_performance_cargo_graph import PackageId, PackageRecord, package_graph

_REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
_HEX = re.compile(r"[0-9a-f]{64}")
Graph = Mapping[PackageId, PackageRecord]


def _registry_package(identity: PackageId, record: PackageRecord) -> None:
    checksum = record[0]
    if (identity[2] != _REGISTRY or not checksum or not _HEX.fullmatch(checksum)
            or checksum == "0" * 64):
        raise ValueError("HTML measurement dependency has no registry checksum")


class ProductDependencies:
    """Use the product lock as an independent witness for every measurement edge."""

    def __init__(self, lock: bytes) -> None:
        self.graph = package_graph(lock)
        owners = [key for key in self.graph if key[0] == "katana-render-html"]
        if len(owners) != 1 or owners[0][2] is not None or self.graph[owners[0]][0] is not None:
            raise ValueError("expected one local HTML product in Cargo.lock")
        self.html = owners[0]
        self.direct = self.graph[self.html][1]
        support = [key for key in self.direct if key[0] == "katana-render-support"]
        if len(support) != 1:
            raise ValueError("HTML product support dependency is missing or ambiguous")
        self.support = support[0]
        _registry_package(self.support, self.graph[self.support])

    def verify(
        self,
        parent_roots: tuple[PackageId, ...],
        current_roots: tuple[PackageId, ...],
        closure: Graph,
        support_record: PackageRecord,
    ) -> None:
        # 本体の開発依存だけがsupportのtest-supportを有効にする。計器からは両方を直接検査する。
        checksum, edges = self.graph[self.support]
        test_edges = tuple(key for key in current_roots if key[0] in {"nix", "tempfile"})
        production = tuple(edge for edge in edges if edge not in test_edges)
        if support_record != (checksum, production):
            raise ValueError("HTML support package differs from the product")
        # 比較対象の名前を過去の計器と照合し、実際に使う版と全経路を本体に照合する。
        names = sorted(key[0] for key in parent_roots)
        if len(set(names)) != len(names) or sorted(key[0] for key in current_roots) != names:
            raise ValueError("measurement dependency names differ from the parent")
        expected = tuple(sorted(edge for edge in self.direct if edge[0] in names))
        if expected != current_roots:
            raise ValueError("measurement roots differ from the HTML product")
        for identity, record in closure.items():
            _registry_package(identity, record)
            if self.graph.get(identity) != record:
                raise ValueError("measurement dependency closure differs from product: " + identity[0])
