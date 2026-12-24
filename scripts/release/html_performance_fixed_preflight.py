"""ビルド前に、固定済みの操作と撮影結果を既存の判定処理で照合する。"""
from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

import html_performance_frozen_projection as fixed
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate


def check_catalog(root: Path, manifest: Path) -> None:
    with producer.candidate_build_locks(root):
        head = gate.git(root, "rev-parse", "HEAD").strip()
        reference = fixed.load_committed_reference(root, head, transported=root / fixed.REFERENCE_PATH)
        conditions, *_ = producer.load_catalog_conditions(root, manifest)
        ids = [condition["condition_id"] for condition in conditions]
        gate.require(len(ids) == len(set(ids)) == 84 and set(ids) == set(reference),
                     "fixed reference condition inventory differs")
        errors: list[tuple[str, ValueError]] = []
        for condition in conditions:
            name = condition["condition_id"]
            row = gate._object(reference[name], "fixed reference condition")
            plan = gate._object(condition["operation_plan"], "candidate operation plan")
            try:
                fixed.read_fixed_measurements(row, plan)
            except ValueError as error:
                errors.append((name, error))
        if errors:
            names = ", ".join(name for name, _ in errors)
            raise ValueError(f"fixed reference mismatch {len(errors)}/84: {names}") from errors[0][1]


def preflight(root: Path, arguments: Sequence[str]) -> None:
    parser = argparse.ArgumentParser(allow_abbrev=False, add_help=False)
    parser.add_argument("--catalog-plan", type=Path)
    parser.add_argument("--repo", type=Path, default=root)
    args, _ = parser.parse_known_args(arguments)
    if args.catalog_plan is not None:
        # 既存の最終検査は入力の差し替えも検出するため必ず残す。
        check_catalog((root / args.repo).resolve(), (root / args.catalog_plan).resolve())
