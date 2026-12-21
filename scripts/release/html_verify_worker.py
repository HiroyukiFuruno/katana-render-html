from __future__ import annotations

from html_performance_worker_output import invocation_order
from html_verify_bundle import Bundle
from html_verify_fields import JsonObject
from html_verify_guard import require
from html_verify_json_fields import _array, _object, _objects


def _validate_worker_lifecycle_identity(
    expected: JsonObject, row: JsonObject, lifecycle: JsonObject, *, sample: int, exit_code: int,
) -> None:
    identity = _object(lifecycle.get("identity"), "worker lifecycle identity")
    pid = identity.get("pid")
    argv = _array(lifecycle.get("argv"), "worker lifecycle argv")
    catalog = _object(expected.get("catalogCondition"), "catalog condition")
    viewport = _object(expected.get("viewport"), "worker viewport")
    operation_plan = _object(expected.get("operationPlanRef"), "operation plan reference")
    worker_output = invocation_order(expected, row).get("output")
    require(
        lifecycle.get("role") == "worker" and lifecycle.get("exitCode") == exit_code
        and type(pid) is int and pid > 0
        and lifecycle.get("groupClosed") is True and lifecycle.get("rawFdsClosed") is True
        and lifecycle.get("failure") is None and lifecycle.get("cleanupFailure") is None
        and len(argv) == 9 and argv[0] == row.get("executable")
        and argv[1:3] == ["--worker", str(sample)]
        and argv[3] == catalog.get("fixture_path") and argv[4] == worker_output
        and argv[5] == operation_plan.get("path")
        and argv[6:] == [str(viewport["width"]), str(viewport["height"]),
                         str(viewport["scale"])],
        "worker lifecycle/argv differs",
    )


def _validate_noncomparable_raw_streams(
    bundle: Bundle, lifecycle: JsonObject, fragment: str,
) -> None:
    raw = _objects(lifecycle.get("raw"), "worker lifecycle raw streams")
    require(len(raw) == 2, "known baseline worker raw stream count differs")
    stream_data: dict[str, bytes] = {}
    for item in raw:
        pin = {"path": item.get("path"), "sha256": item.get("sha256")}
        path = bundle.file(pin)
        if path.name == "stdout.raw":
            stream_data["stdout"] = path.read_bytes()
        elif path.name == "stderr.raw":
            stream_data["stderr"] = path.read_bytes()
    expected_error = (
        f'Error: RuntimeFailure {{ error: "navigation is not allowed: {fragment}" }}'
    ).encode()
    require(set(stream_data) == {"stdout", "stderr"}
            and stream_data["stderr"].splitlines() == [expected_error],
            "known baseline fragment refusal diagnostic differs")
