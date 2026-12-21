from __future__ import annotations

import math

from html_verification_context import gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import json_object


class ScrollTimeTest(MeasurementFixture):
    def test_zero_full_y_time_rejects_missing_proof_and_invalid_elapsed(self) -> None:
        viewport = {"width": 1280, "height": 900, "scale": 1}
        full_y = {
            "elapsed_ms": 0,
            "peak_rss_bytes": 1,
            "actual_bottom": True,
            "scroll_steps": 0,
            "max_scroll": 0,
            "final_scroll_y": 0,
            "max_frame_elapsed_ms": 0,
            "frame": {
                "scroll_y": 0,
                "content_height": 900,
                "viewport": viewport,
            },
        }
        sample = {"viewport": viewport, "phases": {"full_y": full_y}}
        self.assertEqual(
            gate._phase_sample(sample, "full_y"),
            (0.0, 1.0),
        )
        for field in (
            "actual_bottom",
            "scroll_steps",
            "max_scroll",
            "final_scroll_y",
            "max_frame_elapsed_ms",
        ):
            incomplete = {key: value for key, value in full_y.items() if key != field}
            with self.subTest(missing_proof=field), self.assertRaisesRegex(
                ValueError, "must be finite and positive"
            ):
                gate._phase_sample({"viewport": viewport, "phases": {"full_y": incomplete}}, "full_y")
        incomplete_frame = {**full_y, "frame": {}}
        with self.assertRaisesRegex(ValueError, "must be finite and positive"):
            gate._phase_sample(
                {"viewport": viewport, "phases": {"full_y": incomplete_frame}}, "full_y"
            )
        base_frame = json_object(full_y["frame"])
        mismatched_frame = {
            **full_y,
            "frame": {
                **base_frame,
                "viewport": {"width": 1279, "height": 900, "scale": 1},
            },
        }
        with self.assertRaisesRegex(ValueError, "must be finite and positive"):
            gate._phase_sample(
                {"viewport": viewport, "phases": {"full_y": mismatched_frame}}, "full_y"
            )
        too_tall_frame = {
            **full_y,
            "frame": {**base_frame, "content_height": 901},
        }
        with self.assertRaisesRegex(ValueError, "must be finite and positive"):
            gate._phase_sample(
                {"viewport": viewport, "phases": {"full_y": too_tall_frame}}, "full_y"
            )
        for content_height in (0, -1, math.nan, math.inf, True, None):
            invalid_frame = {**full_y, "frame": {**base_frame, "content_height": content_height}}
            with self.subTest(content_height=content_height), self.assertRaisesRegex(
                ValueError, "must be finite and positive"
            ):
                gate._phase_sample(
                    {"viewport": viewport, "phases": {"full_y": invalid_frame}}, "full_y"
                )

        for key, invalid_viewport_value in (("height", 0), ("scale", 0), ("scale", math.inf)):
            invalid_viewport = {**viewport, key: invalid_viewport_value}
            invalid_frame = {**full_y, "frame": {**base_frame, "viewport": invalid_viewport}}
            with self.subTest(viewport_field=key), self.assertRaisesRegex(
                ValueError, "must be finite and positive"
            ):
                gate._phase_sample(
                    {"viewport": invalid_viewport, "phases": {"full_y": invalid_frame}},
                    "full_y",
                )

        for elapsed in (-1, math.nan, math.inf, True, None):
            invalid = {**full_y, "elapsed_ms": elapsed}
            expected_error = (
                "must be numeric"
                if elapsed is True or elapsed is None
                else "must be finite and positive"
            )
            with self.subTest(elapsed_ms=elapsed), self.assertRaisesRegex(
                ValueError, expected_error
            ):
                gate._phase_sample(
                    {"viewport": viewport, "phases": {"full_y": invalid}}, "full_y"
                )
