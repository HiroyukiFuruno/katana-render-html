from __future__ import annotations

import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_catalog import CatalogFixture


class CatalogActionTest(CatalogFixture):
    def test_producer_reuses_strict_observed_pointer_mapping(self) -> None:
        evidence: gate.JsonObject = {"steps": [
            {"kind": kind, "targetNodeId": 4, "x": 14.0, "y": 22.0}
            for kind in ("move", "down", "up")
        ], "hashBefore": "", "hashAfter": "#a", "destination": "#a"}
        stream = producer._catalog_operation_stream("navigation-pointer-click", evidence)
        self.assertEqual([item["kind"] for item in stream],
                         ["pointer_move", "pointer_down", "pointer_up"])
        self.assertEqual(stream[0]["x"], 14.0)

    def test_unknown_catalog_kind_fails_before_any_build(self) -> None:
        with self.assertRaisesRegex(ValueError, "unsupported finite catalog operation"):
            producer._catalog_operation_stream("future-operation", {"steps": []})
