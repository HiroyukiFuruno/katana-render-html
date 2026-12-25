import fs from "node:fs";
import { assertExpectedStateMatches, type JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { strictRecord, strictText } from "./stage-score-provenance";
import { finite, record } from "./stage-score-values";

export function assertStrictEvidence(
  image: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  evidencePath: string,
  candidateSha: string,
  binarySha256: string,
): void {
  const evidence = strictRecord(
    JSON.parse(fs.readFileSync(evidencePath, "utf8")),
    "operation evidence",
  );
  if (
    sha256File(evidencePath) !== strictText(image.operationEvidenceSha256, "operation evidence SHA")
  )
    throw new Error(`operation evidence changed: ${strictText(image.key, "image key")}`);
  if (
    evidence.status !== "matched" ||
    evidence.sourceSha256 !== expectation.sourceSha256 ||
    evidence.binarySha256 !== binarySha256 ||
    evidence.candidateSha256 !== candidateSha
  )
    throw new Error(`operation evidence provenance differs: ${strictText(image.key, "image key")}`);
  assertEvidenceTuple(evidence, expectation, strictText(image.key, "image key"));
  assertEvidenceIdentity(evidence, expectation, strictText(image.key, "image key"));
  if (expectation.kind === "state") {
    if (expectation.expectedState === undefined || evidence.observedState === undefined)
      throw new Error(
        `operation evidence state is incomplete: ${strictText(image.key, "image key")}`,
      );
    assertExpectedStateMatches(expectation.expectedState, evidence.observedState);
  }
  if (
    evidence.kind === "scroll" &&
    finite(evidence.requestedY, "requested scroll") !==
      finite(expectation.requestedY, "expected requested scroll")
  )
    throw new Error(
      `operation evidence requested scroll differs: ${strictText(image.key, "image key")}`,
    );
  if (evidence.kind === "toc") {
    if (
      strictText(evidence.destination, "TOC destination") !==
        strictText(expectation.destination, "expected TOC destination") ||
      strictText(evidence.hash, "TOC hash") !== strictText(expectation.hash, "expected TOC hash")
    )
      throw new Error(
        `operation evidence destination differs: ${strictText(image.key, "image key")}`,
      );
  }
}

function assertEvidenceTuple(
  evidence: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  key: string,
): void {
  for (const field of [
    "caseId",
    "state",
    "actualScrollY",
    "maxScrollY",
    "targetVisible",
    "nonce",
  ]) {
    if (
      evidence[field] === undefined ||
      expectation[field] === undefined ||
      evidence[field] !== expectation[field]
    )
      throw new Error(`operation evidence tuple differs: ${key}`);
  }
}

function assertEvidenceIdentity(
  evidence: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  key: string,
): void {
  if (
    evidence.key !== expectation.key ||
    evidence.kind !== expectation.kind ||
    !sameViewport(evidence.viewport, expectation.viewport) ||
    strictText(evidence.observedHash, "observed hash") !==
      strictText(expectation.observedHash, "expected observed hash")
  )
    throw new Error(`operation evidence identity differs: ${key}`);
}

export function sameViewport(left: JsonValue | undefined, right: JsonValue | undefined): boolean {
  if (!record(left) || !record(right)) return false;
  return left.width === right.width && left.height === right.height && left.scale === right.scale;
}
