from __future__ import annotations

import math

from html_verify_fields import JsonObject

PHASES = ("cold_open", "warm_open", "re_display", "full_y", "post_operation", "same_session_resize")
DISPLAY_COMPLETION_PHASES = (
    "cold_open",
    "warm_open",
    "re_display",
    "post_operation",
    "same_session_resize",
)
DISPLAY_COMPLETION_LIMIT_MS = 3_000.0


def _number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be numeric")
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{label} must be finite and positive")
    return number


def _nonnegative_number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be numeric")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{label} must be finite and nonnegative")
    return number


def _percentile(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def _is_proven_zero_scroll_full_y(sample: JsonObject, value: JsonObject) -> bool:
    frame = value.get("frame")
    viewport = sample.get("viewport")
    frame_viewport = frame.get("viewport") if isinstance(frame, dict) else None
    content_height = frame.get("content_height") if isinstance(frame, dict) else None
    if (
        not isinstance(viewport, dict)
        or not isinstance(frame_viewport, dict)
        or frame_viewport != viewport
    ):
        return False
    height = viewport.get("height")
    scale = _finite_number(viewport.get("scale"))
    content_height_number = _finite_number(content_height)
    if (
        type(height) is not int
        or height <= 0
        or scale is None
        or scale <= 0
        or content_height_number is None
        or content_height_number <= 0
    ):
        return False
    logical_height = height / scale
    return (
        value.get("actual_bottom") is True
        and type(value.get("scroll_steps")) is int
        and value["scroll_steps"] == 0
        and _is_finite_zero(value.get("max_scroll"))
        and _is_finite_zero(value.get("final_scroll_y"))
        and _is_finite_zero(value.get("max_frame_elapsed_ms"))
        and isinstance(frame, dict)
        and _is_finite_zero(frame.get("scroll_y"))
        and math.isfinite(logical_height)
        and math.floor(content_height_number + 0.5) <= logical_height
    )


def _finite_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _is_finite_zero(value: object) -> bool:
    number = _finite_number(value)
    return number is not None and number == 0
