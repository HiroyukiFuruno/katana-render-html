from __future__ import annotations

import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

import verify_html_performance_evidence as gate
from html_production_process_contract import MeasurementRole
from html_production_worker_environment import (
    _worker_environment_projection,
    _worker_runtime_identity,
)
from shared_native_process import process_proof as _process_proof


class WorkerAttemptObservation(NamedTuple):
    record: gate.JsonObject
    result: subprocess.CompletedProcess[bytes] | None
    error: BaseException | None


def _measurement_command(args: Sequence[str], *, role: MeasurementRole, log_directory: Path,
                         cwd: Path | None = None, env: Mapping[str, str] | None = None,
                         check: bool = True, input_bytes: bytes | None = None,
                         lifecycle_sink: Callable[[Path], None] | None = None,
                         native_attempt_token: str | None = None,
                         runtime_execution_sink: Callable[[gate.JsonObject], None] | None = None,
                         interaction: Callable[[subprocess.Popen[bytes], Path, float], None] | None = None,
                         ) -> subprocess.CompletedProcess[bytes]:
    """既存producerのpatch surfaceを保った共通process-proof adapter。"""
    return _process_proof._measurement_command(
        args, role=role, log_directory=log_directory, cwd=cwd, env=env, check=check,
        input_bytes=input_bytes, lifecycle_sink=lifecycle_sink,
        native_attempt_token=native_attempt_token,
        runtime_execution_sink=runtime_execution_sink, interaction=interaction,
        worker_environment_projection=_worker_environment_projection if runtime_execution_sink is not None else None,
        worker_runtime_identity=_worker_runtime_identity if runtime_execution_sink is not None else None,
    )


observe_native_cli_command = _process_proof.observe_native_cli_command
