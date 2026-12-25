from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class ResumeFixture(BatchFixture):
    def resume_context_fixture(
        self, directory: Path, rows: list[gate.JsonObject],
        pins: Sequence[typed_producer.FilePin],
    ) -> tuple[gate.Bundle, gate.JsonObject]:
        context = producer.write(directory / "context-before.json", {"inputs": rows})
        bundle_path = directory / "bundle"
        producer.write_transport_bundle(bundle_path, "a" * 40, [*pins, context], [])
        return gate.Bundle(bundle_path), {"contexts": {"before": context}}

    def closed_plan_batch(
        self, directory: Path, rows: list[gate.JsonObject],
        pins: Sequence[typed_producer.FilePin],
        catalog_validation: typed_producer.FilePin | None = None,
    ) -> tuple[gate.Bundle, gate.JsonObject]:
        source = producer.write(directory / "source.json", {"head": "a" * 40})
        context = producer.write(directory / "context.json", {"inputs": rows})
        bundle_path = directory / "bundle"
        producer.write_transport_bundle(bundle_path, "a" * 40, [source, context, *pins], [])
        producer.write_batch_receipt(
            directory, head="a" * 40, source_before=source, source_end=source,
            context_before=context, context_end=context, build_artifacts={}, build_pins=[],
            condition_ids=[], complete_condition_ids=[], policy_accepted=True,
            attempts=[], bundle=bundle_path, catalog_validation=catalog_validation,
        )
        receipt, bundle, _ = producer.load_closed_batch(directory, self.root)
        return bundle, receipt
