import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { assertOnlyStrictKeys } from "./stage-score";
import type { StageScoreSuiteCondition, TrustedSuiteCondition } from "./stage-score-suite-types";
import { positive, record, required, sha, text } from "./stage-score-suite-values";

export function parseCandidateCondition(value: {
  [key: string]: JsonValue;
}): StageScoreSuiteCondition {
  if (value.trusted !== undefined) throw new Error("candidate suite must not include trusted data");
  assertOnlyStrictKeys(
    value,
    [
      "conditionId",
      "caseId",
      "state",
      "viewport",
      "sourceSha256",
      "binarySha256",
      "binaryPath",
      "operationKind",
      "targetSelector",
      "rawKrrReportPath",
      "rawKrrReportSha256",
      "candidate",
    ],
    "candidate condition",
  );
  return {
    ...parseConditionTuple(value),
    rawKrrReportPath: path.resolve(text(value.rawKrrReportPath, "KRR raw report path")),
    rawKrrReportSha256: sha(text(value.rawKrrReportSha256, "KRR raw report SHA")),
    candidate: required(value.candidate, "candidate condition"),
  };
}

export function parseTrustedCondition(value: { [key: string]: JsonValue }): TrustedSuiteCondition {
  assertOnlyStrictKeys(
    value,
    [
      "conditionId",
      "caseId",
      "state",
      "viewport",
      "sourceSha256",
      "binarySha256",
      "binaryPath",
      "operationKind",
      "targetSelector",
      "chromeReceiptPath",
      "chromeReceiptSha256",
      "trusted",
    ],
    "trusted condition",
  );
  return {
    ...parseConditionTuple(value),
    chromeReceiptPath: path.resolve(text(value.chromeReceiptPath, "Chrome receipt path")),
    chromeReceiptSha256: sha(text(value.chromeReceiptSha256, "Chrome receipt SHA")),
    trusted: required(value.trusted, "trusted condition"),
  };
}

function parseConditionTuple(value: {
  [key: string]: JsonValue;
}): Omit<StageScoreSuiteCondition, "candidate" | "rawKrrReportPath" | "rawKrrReportSha256"> {
  const viewport = record(value.viewport, "condition viewport");
  return {
    conditionId: text(value.conditionId, "condition id"),
    caseId: text(value.caseId, "case id"),
    state: text(value.state, "condition state"),
    viewport: {
      width: positive(viewport.width, "viewport width"),
      height: positive(viewport.height, "viewport height"),
      scale: positive(viewport.scale, "viewport scale"),
    },
    sourceSha256: sha(text(value.sourceSha256, "condition source SHA")),
    binarySha256: sha(text(value.binarySha256, "condition binary SHA")),
    binaryPath: path.resolve(text(value.binaryPath, "condition binary path")),
    operationKind: text(value.operationKind, "condition operation kind"),
    ...(value.targetSelector === undefined
      ? {}
      : { targetSelector: text(value.targetSelector, "condition target selector") }),
  };
}
