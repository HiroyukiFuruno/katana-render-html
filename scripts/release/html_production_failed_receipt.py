from __future__ import annotations

import json
from collections.abc import Callable
from typing import NoReturn

import verify_html_performance_evidence as gate
from html_production_pins import FilePin


def _seal_failed_batch(
    failure: BaseException, seal: Callable[[], FilePin], summary: gate.JsonObject,
) -> NoReturn:
    seal()
    print(json.dumps(summary))
    raise failure


def _finalize_with_failure_receipt(
    finalize: Callable[[], gate.JsonObject | None],
    failure_seal: Callable[[], object] | None,
) -> gate.JsonObject | None:
    try:
        return finalize()
    except BaseException as error:
        if failure_seal is not None:
            try:
                failure_seal()
            except BaseException as seal_error:
                error.add_note(f"failure receipt could not be saved: {seal_error}")
        raise
