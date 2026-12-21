from __future__ import annotations

import io
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, overload

import verify_html_performance_evidence as gate
from html_production_build_support import _bytes
from html_production_process import _measurement_command
from html_production_process_contract import MeasurementRole


@overload
def command(args: Sequence[str], *, text: Literal[True], cwd: Path | None = None,
            env: Mapping[str, str] | None = None, role: MeasurementRole,
            log_directory: Path) -> str: ...


@overload
def command(args: Sequence[str], *, text: Literal[False] = False, cwd: Path | None = None,
            env: Mapping[str, str] | None = None, role: MeasurementRole,
            log_directory: Path) -> bytes: ...


def command(args: Sequence[str], *, text: bool = False, cwd: Path | None = None,
            env: Mapping[str, str] | None = None, role: MeasurementRole,
            log_directory: Path) -> str | bytes:
    result: object = _measurement_command(args, role=role, log_directory=log_directory, cwd=cwd, env=env).stdout
    if text:
        raw = _bytes(result, "command stdout")
        with io.TextIOWrapper(io.BytesIO(raw)) as stream:
            return gate._text(stream.read(), "command stdout")
    if not isinstance(result, bytes):
        raise ValueError("worker stdout must be bytes")
    return result
