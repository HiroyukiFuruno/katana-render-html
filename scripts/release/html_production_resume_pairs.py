from __future__ import annotations

import html_performance_host_load_validation as load_validation
import verify_html_performance_evidence as gate
from html_production_contracts import ExpectedPerformance
from html_production_pins import FilePin
from html_production_receipts import _receipt_file_pin
from html_production_worker_types import CompletedWorkerPair, IncompleteWorkerPair


def _resume_partial_worker_pairs(
    bundle: gate.Bundle, receipt: gate.JsonObject, partial: gate.JsonObject,
    current_expected: ExpectedPerformance, snapshot: FilePin,
) -> tuple[dict[int, CompletedWorkerPair], IncompleteWorkerPair | None]:
    expected = bundle.json(partial["expected"])
    source_pair = gate._object(expected.get("sourcePair"), "partial condition source")
    endpoints = gate._object(expected.get("endpointRefs"), "partial condition endpoints")
    receipt_contexts = gate._object(receipt.get("contexts"), "resumed receipt endpoints")
    receipt_source = gate._object(receipt.get("source"), "resumed receipt source")
    for endpoint in ("before", "end"):
        gate.require(bundle.json(endpoints[endpoint]) == bundle.json(receipt_contexts[endpoint])
                     and bundle.json(source_pair[endpoint]) == bundle.json(receipt_source[endpoint]),
                     "partial condition endpoints differ from resumed receipt")
    gate.require(source_pair.get("snapshot") == snapshot and
                 {key: value for key, value in expected.items()
                  if key not in {"reportPins", "sourcePair", "endpointRefs"}} ==
                 {key: value for key, value in current_expected.items() if key != "reportPins"},
                 "partial condition measurement inputs differ")
    manifest = bundle.json(partial["pairManifest"])
    load_validation.verify_partial_worker_pairs(bundle, expected, manifest)
    orders = gate._objects(manifest["order"], "partial pair order")
    reports = gate._objects(expected["reportPins"], "partial reports")
    saved: dict[int, CompletedWorkerPair] = {}
    for order, value in zip(orders, reports, strict=True):
        index = gate._integer(order["pair_index"], "partial pair index")
        pin = _receipt_file_pin(value, "partial worker report")
        attempts = tuple(_receipt_file_pin(attempt["attemptRecord"], "partial worker attempt")
                         for attempt in gate._objects(order["workerAttempts"], "partial worker attempts"))
        gate.require(index not in saved, "partial worker pair is repeated")
        saved[index] = CompletedWorkerPair(order, pin, bundle.file(pin), attempts)
    incomplete: IncompleteWorkerPair | None = None
    if "incompletePair" in manifest:
        item = gate._object(manifest["incompletePair"], "incomplete worker pair")
        pin = _receipt_file_pin(item["report"], "incomplete worker report")
        report = bundle.json(pin)
        incomplete = IncompleteWorkerPair(gate._object(item["order"], "incomplete worker order"), pin,
                                          gate._objects(report["samples"], "incomplete worker samples"))
    return saved, incomplete
