from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from html_verify_attempt_model import AttemptInputs, AttemptRecord
from html_verify_bundle import Bundle
from html_verify_catalog_input import catalog_operation_stream
from html_verify_contract_constants import HARNESS_ROOT
from html_verify_contracts import SourceContract
from html_verify_execution_inputs import execution_binary_refs, planned_execution_inputs
from html_verify_fields import JsonObject
from html_verify_fixture import _fixture_expected_state
from html_verify_guard import digest, require
from html_verify_json_fields import _object, _objects, _text
from html_verify_numbers import _integer
from html_verify_provenance import provenance_file_refs, validate_context_input_refs


def validate_attempt_inputs(
    bundle: Bundle, root: Path, record: AttemptRecord, source: SourceContract,
    validated_builds: Mapping[str, JsonObject] | None, remote_context: object,
) -> AttemptInputs:
    expected, _, manifest, source_pair, provenance, recorded_root, is_v3, before_context = record
    catalog_expected = expected.get("catalogCondition")
    viewport = _object(expected["viewport"], "viewport")
    plan = bundle.json(expected["operationPlanRef"])
    dom = bundle.json(expected["domStateRef"])
    operation_ref = _object(expected["operationPlanRef"], "operation reference")
    dom_ref = _object(expected["domStateRef"], "DOM reference")
    link_capture_refs: list[JsonObject] = []
    require(operation_ref["sha256"] == expected["operation_plan_sha256"], "operation plan pin differs")
    if catalog_expected is None:
        require(dom_ref["sha256"] == expected["expected_dom_state_sha256"], "DOM pin differs")
        require(plan["fixture_sha256"] == expected["fixture_sha256"] and plan["operation"] == expected["operation"] and plan["expected_dom_state_sha256"] == expected["expected_dom_state_sha256"] and plan["expected_dom_state_path"] == dom_ref["path"], "operation plan differs")
        require(source["source"]["tests/fixtures/html/interaction-fidelity.html"][0] == expected["fixture_sha256"], "performance fixture is not committed source")
        require(dom["inputSha256"] == expected["fixture_sha256"] and _object(dom["states"], "DOM states")["js"] == {"expanded": True, "result": "opened"}, "actual interaction DOM evidence absent")
    else:
        catalog = _object(catalog_expected, "catalog condition")
        evidence_ref = _object(expected.get("operationEvidenceRef"), "operation evidence reference")
        require(dom_ref == evidence_ref and plan.get("profile") == "catalog-plan84"
                and plan.get("conditionId") == catalog["condition_id"]
                and plan.get("caseId") == catalog["case_id"]
                and plan.get("state") == catalog["state"]
                and plan.get("operationKind") == catalog["operation_kind"]
                and plan.get("fixtureSha256") == expected["fixture_sha256"]
                and plan.get("operationEvidenceSha256") == evidence_ref["sha256"],
                "catalog operation plan/evidence binding differs")
        fixture_relative = Path(_text(catalog["fixture_path"], "catalog fixture path")).relative_to(recorded_root).as_posix()
        require(source["source"].get(fixture_relative, (None,))[0] == expected["fixture_sha256"],
                "catalog fixture is not committed source")
        require(dom.get("status") == "observed" and dom.get("conditionId") == catalog["condition_id"]
                and dom.get("caseId") == catalog["case_id"] and dom.get("boundaryState") == catalog["state"]
                and dom.get("operationKind") == catalog["operation_kind"]
                and dom.get("htmlSha256") == expected["fixture_sha256"],
                "catalog operation evidence is not observed or is mismatched")
        raw_viewport = _object(dom.get("viewport"), "raw catalog viewport")
        evidence_path = _text(evidence_ref["path"], "operation evidence path")
        evidence_sha = _text(evidence_ref["sha256"], "operation evidence SHA")
        operation_evidence = _object(dom.get("operationEvidence"), "raw operation evidence")
        require(raw_viewport == viewport
                and dom.get("binarySha256") == plan.get("evidenceBinarySha256")
                and manifest.get("binarySha256") == plan.get("evidenceBinarySha256")
                and plan.get("operationEvidencePath") == evidence_path
                and plan.get("operationEvidenceSha256") == evidence_sha
                and operation_evidence.get("schema") == "krr-html84-operation-evidence-v1"
                and operation_evidence.get("kind") == catalog.get("operation_kind")
                and operation_evidence.get("sourceSha256Before") == expected["fixture_sha256"]
                and operation_evidence.get("sourceSha256After") == expected["fixture_sha256"]
                and plan.get("operationStream") == catalog_operation_stream(
                    _text(catalog["operation_kind"], "catalog operation kind"), operation_evidence,
                    ((_fixture_expected_state(bundle.file({"path": catalog["fixture_path"],
                                                           "sha256": expected["fixture_sha256"]}))
                      if is_v3 else _fixture_expected_state(root / fixture_relative))
                     if catalog.get("operation_kind") in {
                         "script-await-timer-microtask", "script-await-mutation-delivery",
                         "script-real-events", "script-await-resource-font",
                     } else None),
                    dom.get("state"),
                ),
                "catalog raw report, binary, or replayable operation stream differs")
        capture_path = _text(dom.get("capturePath"), "raw report capture path")
        capture_sha = _text(dom.get("captureSha256"), "raw report capture SHA")
        digest(capture_sha)
        capture_ref: JsonObject = {"path": capture_path, "sha256": capture_sha}
        bundle.file(capture_ref)
        if catalog.get("operation_kind") == "navigation-all-pointer-clicks":
            links = _objects(operation_evidence.get("links"), "raw TOC links")
            for link in links:
                link_path = _text(link.get("capturePath"), "TOC capture path")
                link_sha = _text(link.get("captureSha256"), "TOC capture SHA")
                digest(link_sha)
                reference: JsonObject = {"path": link_path, "sha256": link_sha}
                bundle.file(reference)
                link_capture_refs.append(reference)
            require(len(link_capture_refs) == 3, "catalog TOC capture count differs")
        target = _object(operation_evidence.get("target"), "raw operation target")
        require(target.get("visible") is True
                and _integer(target.get("nodeId"), "raw target node") > 0
                and (catalog.get("target_selector") is None
                     or target.get("selector") == catalog.get("target_selector")),
                "catalog raw operation target differs")
    provenance_refs = (provenance_file_refs(dom, file_resolver=bundle.file if remote_context is not None or is_v3 else None)
                       if catalog_expected is not None else [])
    binary_refs = execution_binary_refs(bundle, expected, validated_builds)
    context_inputs = validate_context_input_refs(
        before_context, expected, _object(source_pair["snapshot"], "snapshot reference"),
        capture_ref if catalog_expected is not None else None, link_capture_refs, provenance_refs,
        planned_execution_inputs(
            recorded_root if catalog_expected is not None else root, expected, binary_refs,
            controller_lock_sha=source["source"][HARNESS_ROOT + "Cargo.lock"][0],
        ),
    )
    require(manifest["measurement_executed"] is True and manifest["input_sha256"] == expected["fixture_sha256"] and manifest["environment_sha256"] == provenance["environment_sha256"], "runner context differs")
    if catalog_expected is not None:
        catalog = _object(catalog_expected, "catalog condition")
        require(manifest.get("condition_id") == catalog["condition_id"]
                and manifest.get("operation_evidence_ref") == expected["operationEvidenceRef"],
                "catalog pair manifest condition/evidence differs")
    return AttemptInputs(plan, binary_refs, context_inputs)
