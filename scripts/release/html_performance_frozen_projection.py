"""Write the fixed HTML reference data without copying private observations."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from html_performance_click_reference import bind_conditions, matches_operation
from html_performance_click_reports import ClickReports
from html_performance_fixed_memory import FrozenMeasurements, evaluate_fixed_memory
import html_performance_frozen_reference as frozen
import html_performance_memory_evidence as memory_evidence
import verify_html_performance_evidence as gate


REFERENCE_PATH = "docs/performance/html-performance-frozen-reference.json"
REFERENCE_SHA256 = "70a96b6fa11a97e402095b8ec82a165db84314c2a9c4f839390ca6adc4ffc28f"
HISTORICAL_REFERENCE_SHA256 = "81dafdac3e84a514247f50fd176b1be993425b04134a358ff5b7faf8cbc7d256"


def is_reviewed_reference_sha256(value: object) -> bool:
    return value in (REFERENCE_SHA256, HISTORICAL_REFERENCE_SHA256)


def load_committed_reference(root: Path, head: str, *, transported: Path | None = None,
                             measurement_environment: gate.JsonObject | None = None,
                             git_query: gate.GitQuery | None = None) -> gate.JsonObject:
    value = gate._git_output(root, ("show", f"{head}:{REFERENCE_PATH}"), git_query=git_query)
    if not isinstance(value, bytes):
        raise ValueError("fixed reference Git blob is not binary")
    digest = hashlib.sha256(value).hexdigest()
    gate.require(is_reviewed_reference_sha256(digest),
                 "fixed reference differs from its reviewed SHA256")
    if measurement_environment is not None:
        gate.require(digest == REFERENCE_SHA256, "new measurements require the current fixed reference")
    if transported is not None:
        gate.require(gate.sha256(transported) == digest,
                     "transported fixed reference differs from committed data")
    payload = gate._object(json.loads(value), "committed fixed reference")
    fields = {"schema", "originalBundleManifestSha256", "conditions"}
    if payload.get("schema") == "krr-html-frozen-performance-reference-v2":
        fields.add("measurementEnvironment")
        validate_measurement_environment(payload.get("measurementEnvironment"), measurement_environment)
    else:
        gate.require(payload.get("schema") == "krr-html-frozen-performance-reference-v1",
                     "fixed reference projection schema differs")
        gate.require(measurement_environment is None, "fixed reference has no recorded measurement environment")
    gate.require(set(payload) == fields, "fixed reference projection fields differ")
    gate.digest(payload.get("originalBundleManifestSha256"))
    rows = gate._object(payload.get("conditions"), "fixed reference conditions")
    gate.require(len(rows) == 84, "all 84 fixed reference conditions required")
    return bind_conditions(rows, digest, ClickReports(root, root / REFERENCE_PATH, transported))


def validate_measurement_environment(value: object, observed: gate.JsonObject | None) -> None:
    environment = gate._object(value, "fixed reference measurement environment")
    fields = {"platform", "cpuCount", "rustc", "cargo"}
    gate.require(set(environment) == fields, "fixed reference measurement environment fields differ")
    for name in ("platform", "rustc", "cargo"):
        gate._text(environment[name], f"fixed reference {name}")
    gate.require(gate._integer(environment["cpuCount"], "fixed reference CPU count") > 0,
                 "fixed reference CPU count is invalid")
    if observed is not None:
        differences = sorted(name for name in fields if environment[name] != observed.get(name))
        gate.require(not differences, "fixed reference measurement environment differs: " + ", ".join(differences))


def project_condition(reference: frozen.FrozenCondition) -> gate.JsonObject:
    reports = {index: gate.read_json(path) for index, path in enumerate(reference.sample_reports)}
    samples = memory_evidence._validated_samples(reports)
    gate.require(len(samples) == 25, "fixed reference condition requires 25 samples")
    phases: dict[str, list[list[float]]] = {}
    for phase in gate.PHASES:
        phases[phase] = [list(gate._phase_sample(sample, phase)) for sample in samples]
    fixture = gate._text(reference.catalog_condition.get("fixture_sha256"), "reference fixture SHA256")
    gate.digest(fixture)
    return {
        "operationIdentitySha256": reference.operation_identity_sha256,
        "operationPlanSha256": reference.operation_plan_sha256,
        "fixtureSha256": fixture,
        "noScrollFullY": memory_evidence._proven_no_scroll(samples),
        "fullYMatchesRedisplayRss": memory_evidence._full_y_rss_matches_re_display(samples),
        "phases": phases,
    }


def read_fixed_measurements(row: gate.JsonObject, plan: gate.JsonObject) -> FrozenMeasurements:
    gate.require(row.get("fixtureSha256") == plan.get("fixtureSha256")
                 and matches_operation(row, plan),
                 "fixed reference fixture or operation differs from candidate")
    phases = gate._object(row.get("phases"), "fixed reference phases")
    gate.require(set(phases) == set(gate.PHASES), "fixed reference phases differ")
    no_scroll, matches = row.get("noScrollFullY"), row.get("fullYMatchesRedisplayRss")
    if not isinstance(no_scroll, bool) or not isinstance(matches, bool):
        raise ValueError("fixed reference scroll facts must be boolean")
    result: dict[str, tuple[tuple[float, float], ...]] = {}
    for phase in gate.PHASES:
        observations = gate._array(phases[phase], "fixed reference phase observations")
        gate.require(len(observations) == 25, "fixed reference phase requires 25 observations")
        result[phase] = tuple(_elapsed_and_rss(value, allow_zero=no_scroll and phase == "full_y")
                              for value in observations)
    return FrozenMeasurements(result, no_scroll, matches)


def _elapsed_and_rss(value: object, *, allow_zero: bool) -> tuple[float, float]:
    items = gate._array(value, "fixed reference sample")
    gate.require(len(items) == 2, "fixed reference sample must contain elapsed time and RSS")
    elapsed = float(gate._numeric(items[0], "fixed reference elapsed time"))
    rss = gate._number(items[1], "fixed reference RSS")
    gate.require(math.isfinite(elapsed) and (elapsed > 0 or (allow_zero and elapsed == 0)),
                 "invalid fixed reference elapsed time")
    return elapsed, rss


def compare_candidate_reports(rows: gate.JsonObject, plan: gate.JsonObject, expected: gate.JsonObject,
                              paths: list[Path], retained: list[float]) -> gate.JsonObject:
    condition = gate._text(plan.get("conditionId"), "fixed candidate condition ID")
    reference = read_fixed_measurements(gate._object(rows.get(condition), "fixed reference condition"), plan)
    gate.require(len(paths) == 5, "five measured candidate reports required")
    samples: list[gate.JsonObject] = []
    for pair, path in enumerate(paths):
        report = gate.read_json(path)
        arm, observed = gate._validate_report(report, expected)
        gate.require(arm == "candidate" and report.get("pair_index") == pair
                     and report.get("measurement_executed") is True and not report.get("failure")
                     and [sample.get("sample") for sample in observed] == list(range(5)),
                     "fixed reference candidate reports differ")
        for sample in observed:
            gate.validate_measurement_sample(sample, expected, plan, candidate=True)
        samples.extend(observed)
    return evaluate_fixed_memory(reference, samples, retained)


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--bundle", type=Path, required=True)
    args.add_argument("--repo", type=Path, default=Path.cwd())
    args.add_argument("--head", required=True)
    args.add_argument("--donor-checkout", type=Path)
    args.add_argument("--output", type=Path, required=True)
    options = args.parse_args()
    conditions = frozen.load_frozen_conditions(options.bundle, options.repo, options.head,
                                                donor_checkout=options.donor_checkout)
    fields = {name: project_condition(condition) for name, condition in conditions.items()}
    payload = {"schema": "krr-html-frozen-performance-reference-v1",
               "originalBundleManifestSha256": gate.sha256(options.bundle / "bundle.json"),
               "conditions": fields}
    with options.output.open("x") as stream:
        json.dump(payload, stream, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
