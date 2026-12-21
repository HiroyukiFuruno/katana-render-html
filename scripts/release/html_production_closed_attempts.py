from __future__ import annotations

import os
import platform
from collections.abc import Mapping, Sequence
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_inventory import file_state
from html_production_pins import FilePin
from html_production_process_contract import _environment_sha256
from html_production_receipts import _attempt_condition_id


def _complete_batch_attempts(
    bundle: gate.Bundle,
    attempts: Sequence[dict[str, FilePin]],
    complete_ids: Sequence[str],
) -> list[dict[str, FilePin]]:
    selected = [attempt for attempt in attempts
                if _attempt_condition_id(bundle, attempt) in set(complete_ids)]
    gate.require(len(selected) == len(complete_ids),
                 "batch complete condition ids are duplicated")
    actual_ids = [_attempt_condition_id(bundle, attempt) for attempt in selected]
    gate.require(actual_ids == list(complete_ids),
                 "batch complete condition order differs from attempts")
    return selected


def _reassessment_candidates(bundle: gate.Bundle,
                             attempts: Sequence[dict[str, FilePin]]) -> list[dict[str, FilePin]]:
    candidates: list[dict[str, FilePin]] = []
    for attempt in attempts:
        expected = bundle.json(attempt["expected"])
        result = bundle.json(attempt["result"])
        policy = gate._object(result.get("policy"), "condition policy")
        records = policy.get("phaseRecords")
        candidate_only = result.get("comparisonStatus") in ("nonComparable", "fixedReference")
        required = len(gate.PHASES) * (25 if candidate_only else 50)
        if ("memoryPolicy" in result and "memoryRetentionRef" in expected
                and type(records) is int and records == required
                and not result.get("failure") and not result.get("endpointFailure")):
            candidates.append(attempt)
    return candidates


def _validate_live_epoch_inputs(context_value: gate.JsonObject, root: Path,
                                environment: Mapping[str, str]) -> None:
    """Recheck every recorded file and runtime environment without repinning it."""
    actual_environment = dict(environment)
    actual_environment["GIT_OPTIONAL_LOCKS"] = "0"
    cargo_home = Path(actual_environment.get("CARGO_HOME", str(Path.home() / ".cargo"))).resolve()
    configs = gate._objects(context_value.get("config"), "epoch config")
    expected_configs = (root / ".cargo/config.toml", root / ".cargo/config",
                        cargo_home / "config.toml", cargo_home / "config")
    gate.require([row.get("path") for row in configs] == [str(path) for path in expected_configs],
                 "partial epoch config inventory differs")
    for section in ("inputs", "config"):
        for row in gate._objects(context_value.get(section), "epoch " + section):
            path = Path(gate._text(row.get("path"), "epoch input path"))
            gate.require(path.is_absolute() and file_state(path) == row,
                         "partial epoch live " + section + " differs")
    preference = gate._object(context_value.get("preference"), "epoch preference")
    preference_path = Path(gate._text(preference.get("path"), "epoch preference path"))
    gate.require(preference_path == Path.home() / ".CFUserTextEncoding"
                 and file_state(preference_path) == preference,
                 "partial epoch live preference differs")
    gate.require(context_value.get("scope") == {"registry": str(cargo_home / "registry"),
                                                 "target": str(root / "target")},
                 "partial epoch live cache scope differs")
    tool = gate._object(context_value.get("toolContext"), "epoch tool context")
    gate.require(set(tool) == {"rustc", "cargo", "platform", "cpuCount", "environmentSha256"}
                 and tool.get("environmentSha256") == _environment_sha256(actual_environment)
                 and tool.get("platform") == platform.platform() and tool.get("cpuCount") == os.cpu_count(),
                 "partial epoch live environment differs")
