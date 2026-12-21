from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import cast

from html_verification_context import JsonObject


def json_object(value: object) -> JsonObject:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise TypeError("fixture value must be a JSON object")
    return cast(JsonObject, value)


def json_array(value: object) -> list[object]:
    if not isinstance(value, list):
        raise TypeError("fixture value must be a JSON array")
    return cast(list[object], value)


def json_text(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError("fixture value must be text")
    return value


def json_path_name(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError("fixture path must be text")
    return Path(value).name


def json_object_at(value: object, *path: str | int) -> JsonObject:
    current = value
    for part in path:
        if isinstance(current, dict) and isinstance(part, str):
            current = current[part]
        elif isinstance(current, list) and isinstance(part, int):
            current = current[part]
        else:
            raise TypeError("fixture JSON path does not identify an object")
    return json_object(current)


def actual_catalog_operation_kinds() -> dict[str, str]:
    repository = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory() as temporary:
        plan_path = Path(temporary) / "catalog-plan.json"
        subprocess.run(
            ["bun", "scripts/html/fidelity-acceptance-cli.ts",
             "catalog-stage90-plan", str(plan_path)],
            cwd=repository, check=True, capture_output=True, text=True,
        )
        plan = json_object(json.loads(plan_path.read_text()))
    conditions = json_array(plan.get("conditions"))
    return {
        json_text(condition.get("conditionId")): json_text(condition.get("operationKind"))
        for condition in map(json_object, conditions)
    }


def json_array_at(value: object, *path: str | int) -> list[object]:
    current = value
    for part in path:
        if isinstance(current, dict) and isinstance(part, str):
            current = current[part]
        elif isinstance(current, list) and isinstance(part, int):
            current = current[part]
        else:
            raise TypeError("fixture JSON path does not identify an array")
    return json_array(current)
