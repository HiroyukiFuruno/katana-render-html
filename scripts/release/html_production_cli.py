from __future__ import annotations

import argparse
import json
import os
from contextlib import nullcontext
from pathlib import Path
from typing import cast

import html_performance_retained_runs as retained_runs
import verify_html_performance_evidence as gate
from html_production_batch_options import BatchOptions
from html_production_candidate_proof import produce_candidate_build_proof
from html_production_locks import candidate_build_locks
from html_production_orchestration import produce
from html_production_provenance_types import FixedEpochContextInput
from html_production_selection import _checked_requested_ids


def main() -> None:
    parser = argparse.ArgumentParser(description="公開対象のclean sourceからbaseline/candidateを実行して3幅のpaired証跡を生成する。")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path)
    parser.add_argument("--managed-retention", action="store_true",
                        help="keep the marked baseline and the latest sealed comparison")
    parser.add_argument("--retention-baseline", type=Path,
                        help="register a verified copy of the marked baseline in managed storage")
    parser.add_argument("--capacity-binding", type=Path)
    parser.add_argument("--capacity-binding-sha256")
    parser.add_argument("--interaction-report", type=Path,
                        help="bind the canonical interaction report within the managed run")
    parser.add_argument("--catalog-plan", type=Path)
    parser.add_argument(
        "--max-conditions", type=int,
        help="run at most this many not-yet-complete catalog conditions",
    )
    parser.add_argument(
        "--condition-id", action="append",
        help="measure only this catalog condition; may be repeated",
    )
    parser.add_argument(
        "--resume-batch", type=Path,
        help="reuse only the closed, strictly validated conditions from this batch",
    )
    parser.add_argument("--reference-parent-wrapper", type=Path)
    parser.add_argument("--reference-parent-wrapper-sha256")
    parser.add_argument("--fixed-epoch-origin", type=Path)
    parser.add_argument("--same-binary-control", metavar="CONDITION_ID")
    parser.add_argument("--same-binary-batch-sha256")
    parser.add_argument("--candidate-build-only", action="store_true")
    parser.add_argument("--fixed-reference", action="store_true",
                        help="measure only the candidate against the committed fixed reference")
    parser.add_argument(
        "--diagnostic-only",
        action="store_true",
        help="produce a catalog-bound diagnostic bundle while retaining acceptance=false",
    )
    args = parser.parse_args()
    comparison = not (args.candidate_build_only or args.diagnostic_only or args.same_binary_control is not None)
    managed = args.managed_retention or (comparison and args.output is None
                                         and os.environ.get("GITHUB_ACTIONS") != "true")
    if managed and (not comparison or args.output is not None):
        parser.error("managed retention requires a catalog comparison without --output")
    if args.retention_baseline is not None and not managed:
        parser.error("--retention-baseline requires managed retention")
    if args.interaction_report is not None and (not managed or args.capacity_binding is not None
                                               or args.capacity_binding_sha256 is not None):
        parser.error("--interaction-report requires managed retention without an explicit capacity binding")
    unmanaged_output = (args.output or Path("tmp/html-performance-producer")).resolve()
    if args.condition_id is not None:
        if args.catalog_plan is None or args.same_binary_control is not None or args.candidate_build_only:
            parser.error("--condition-id requires catalog production")
        try:
            _checked_requested_ids(args.condition_id, args.max_conditions)
        except ValueError as error:
            parser.error(str(error))
    if args.candidate_build_only:
        if (args.catalog_plan is not None or args.capacity_binding is None
                or args.capacity_binding_sha256 is None or args.diagnostic_only
                or args.max_conditions is not None or args.resume_batch is not None
                or args.reference_parent_wrapper is not None
                or args.reference_parent_wrapper_sha256 is not None
                or args.fixed_epoch_origin is not None or args.same_binary_control is not None
                or args.same_binary_batch_sha256 is not None):
            parser.error("candidate build-only mode requires capacity binding pins and no catalog plan")
        repo = args.repo.resolve()
        with candidate_build_locks(repo):
            result = produce_candidate_build_proof(
                repo, unmanaged_output, args.capacity_binding, args.capacity_binding_sha256,
            )
        print(json.dumps(result, sort_keys=True))
        return
    if args.catalog_plan is None and args.same_binary_control is None:
        parser.error("--catalog-plan is required for HTML performance production")
    if args.max_conditions is not None and not 0 < args.max_conditions <= 84:
        parser.error("--max-conditions must be between 1 and 84")
    if (args.reference_parent_wrapper is None) != (args.reference_parent_wrapper_sha256 is None):
        parser.error("reference parent wrapper requires --reference-parent-wrapper-sha256")
    repo = args.repo.resolve()
    catalog_plan = args.catalog_plan.resolve() if args.catalog_plan is not None else None

    def arguments(destination: Path) -> tuple[Path | None, str | None, Path | None]:
        if args.interaction_report is None:
            return args.capacity_binding, args.capacity_binding_sha256, catalog_plan
        from initialize_ci_capacity_state import write_html_performance_binding

        directory = destination.parent / "capacity"
        catalog_root = catalog_plan.parent.parent if catalog_plan is not None else None
        checksum = write_html_performance_binding(
            str(repo), args.interaction_report, directory=directory, catalog_root=catalog_root,
        )
        return directory / "binding.json", checksum, catalog_plan
    output = (retained_runs.managed_output(repo, baseline=args.retention_baseline)
              if managed else nullcontext(unmanaged_output))
    batch_options: BatchOptions = {}
    if args.fixed_reference:
        batch_options["fixed_reference"] = True
    if args.max_conditions is not None:
        batch_options["max_conditions"] = args.max_conditions
    if args.condition_id is not None:
        batch_options["condition_ids"] = args.condition_id
    if args.resume_batch is not None:
        batch_options["resume_batch"] = args.resume_batch.resolve()
    if args.reference_parent_wrapper is not None:
        batch_options["reference_parent_wrapper"] = args.reference_parent_wrapper.resolve()
        batch_options["reference_parent_wrapper_sha256"] = cast(
            str, args.reference_parent_wrapper_sha256,
        )
    if args.fixed_epoch_origin is not None:
        raw_origin = gate.read_json(args.fixed_epoch_origin.resolve())
        gate.require(set(raw_origin) == {"directory", "manifestSha256", "artifactPath",
                                         "artifactSha256", "head", "workers"},
                     "fixed epoch origin fields differ")
        raw_workers = gate._object(raw_origin["workers"], "fixed epoch workers")
        fixed_origin: FixedEpochContextInput = {
            "directory": Path(gate._text(raw_origin["directory"], "origin directory")).resolve(),
            "manifest_sha256": gate._text(raw_origin["manifestSha256"], "origin manifest SHA"),
            "artifact_path": gate._text(raw_origin["artifactPath"], "origin artifact path"),
            "artifact_sha256": gate._text(raw_origin["artifactSha256"], "origin artifact SHA"),
            "head": gate._text(raw_origin["head"], "origin head"),
            "workers": {role: gate._object(value, "origin worker") for role, value in raw_workers.items()},
        }
        with candidate_build_locks(repo), output as destination:
            if args.same_binary_control is not None:
                if (args.resume_batch is None or args.catalog_plan is not None
                        or args.same_binary_batch_sha256 is None):
                    parser.error("same-binary control requires a pinned batch and no catalog plan")
                import html_performance_same_binary_diagnostic as diagnostic
                diagnostic.run(repo, unmanaged_output, args.resume_batch.resolve(),
                               args.same_binary_batch_sha256, fixed_origin, args.same_binary_control)
                return
            if args.same_binary_batch_sha256 is not None:
                parser.error("same-binary batch SHA requires the diagnostic mode")
            produce(repo, destination, *arguments(destination), fixed_epoch=fixed_origin,
                    _allow_catalog_diagnostic=args.diagnostic_only, **batch_options)
        return
    if args.same_binary_control is not None or args.same_binary_batch_sha256 is not None:
        parser.error("same-binary control requires a fixed epoch origin")
    with candidate_build_locks(repo), output as destination:
        if args.diagnostic_only:
            produce(repo, destination, *arguments(destination), _allow_catalog_diagnostic=True, **batch_options)
        else:
            produce(repo, destination, *arguments(destination), **batch_options)
