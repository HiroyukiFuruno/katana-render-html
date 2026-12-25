from __future__ import annotations

import unittest

from html_verification_context import JsonObject


class PointerFixture(unittest.TestCase):
    @staticmethod
    def pointer_steps() -> list[JsonObject]:
        return [
            {"kind": kind, "targetNodeId": 7, "x": 12.5, "y": 20.0}
            for kind in ("move", "down", "up")
        ]
