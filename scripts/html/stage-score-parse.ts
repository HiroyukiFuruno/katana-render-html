import type { JsonValue } from "./dynamic-state";
import {
  REQUIRED_PHASES,
  STAGE90_THRESHOLD,
  type Stage90Manifest,
  type StageImageResult,
  type StageViewport,
  type TrustedImageExpectation,
  type TrustedPerformance,
  type TrustedStage90Expectations,
} from "./stage-score-types";
import { finite, positiveNumber, record, score, sha, text } from "./stage-score-values";

export function parseStage90(value: JsonValue): Stage90Manifest {
  if (
    !record(value) ||
    value.profile !== "stage90" ||
    value.threshold !== STAGE90_THRESHOLD ||
    !Array.isArray(value.images) ||
    !record(value.performance)
  )
    throw new Error("invalid stage90 profile or threshold");
  return {
    profile: "stage90",
    threshold: 90,
    sourceSha256: sha(value.sourceSha256, "source SHA"),
    binarySha256: sha(value.binarySha256, "binary SHA"),
    images: value.images.map(parseImage),
    performance: parsePerformance(value.performance),
  };
}
export function parseTrusted(value: JsonValue): TrustedStage90Expectations {
  if (
    !record(value) ||
    value.profile !== "stage90" ||
    value.threshold !== 90 ||
    !Array.isArray(value.images) ||
    !Array.isArray(value.tocKeys) ||
    !record(value.performance)
  )
    throw new Error("invalid trusted expectation");
  return {
    profile: "stage90",
    threshold: 90,
    sourceSha256: sha(value.sourceSha256, "trusted source SHA"),
    binarySha256: sha(value.binarySha256, "trusted binary SHA"),
    images: value.images.map(parseTrustedImage),
    tocKeys: value.tocKeys.map((key) => text(key, "TOC key")),
    performance: parseTrustedPerformance(value.performance),
  };
}
function parseImage(value: JsonValue): StageImageResult {
  if (!record(value) || value.operationState !== "matched" || value.targetVisible !== true)
    throw new Error("invalid stage image operation state");
  return {
    ...parseTrustedImage(value),
    rmseScore: score(value.rmseScore),
    maeScore: score(value.maeScore),
    binarySha256: sha(value.binarySha256, "binary SHA"),
    targetVisible: true,
    operationState: "matched",
    evidenceId: text(value.evidenceId, "evidence ID"),
  };
}
function parseTrustedImage(value: JsonValue): TrustedImageExpectation {
  if (!record(value)) throw new Error("invalid trusted image");
  const kind = value.kind;
  if (kind !== "viewport" && kind !== "scroll" && kind !== "toc" && kind !== "state")
    throw new Error("invalid image kind");
  return {
    key: text(value.key, "image key"),
    caseId: text(value.caseId, "case ID"),
    viewport: parseViewport(value.viewport),
    state: text(value.state, "state"),
    kind,
    actualScrollY: finite(value.actualScrollY, "actual scroll Y"),
    maxScrollY: finite(value.maxScrollY, "max scroll Y"),
    viewportHeight: positiveNumber(value.viewportHeight, "viewport height"),
    sourceSha256: sha(value.sourceSha256, "source SHA"),
    referenceSha256: sha(value.referenceSha256, "reference SHA"),
  };
}
function parseViewport(value: JsonValue | undefined): StageViewport {
  if (!record(value)) throw new Error("invalid viewport");
  return {
    width: positiveNumber(value.width, "viewport width"),
    height: positiveNumber(value.height, "viewport height"),
    scale: positiveNumber(value.scale, "viewport scale"),
  };
}
function parsePerformance(value: { [key: string]: JsonValue }): Stage90Manifest["performance"] {
  if (!Array.isArray(value.phases)) throw new Error("invalid performance phases");
  return {
    environment: text(value.environment, "environment"),
    conditionId: text(value.conditionId, "condition"),
    phases: value.phases.map((item) => {
      if (!record(item)) throw new Error("invalid performance phase");
      return {
        name: text(item.name, "phase"),
        observedMs: positiveNumber(item.observedMs, "observed time"),
        baselineMs: positiveNumber(item.baselineMs, "baseline time"),
        observedMemoryBytes: positiveNumber(item.observedMemoryBytes, "observed memory"),
        baselineMemoryBytes: positiveNumber(item.baselineMemoryBytes, "baseline memory"),
        measurementPairs: positiveNumber(item.measurementPairs, "measurement pairs"),
      };
    }),
  };
}
export function parseTrustedPerformance(value: { [key: string]: JsonValue }): TrustedPerformance {
  if (!Array.isArray(value.phases)) throw new Error("invalid trusted performance phases");
  const phases = value.phases.map((item) => {
    if (!record(item)) throw new Error("invalid trusted performance phase");
    return {
      name: text(item.name, "trusted phase"),
      baselineMs: positiveNumber(item.baselineMs, "trusted baseline time"),
      baselineMemoryBytes: positiveNumber(item.baselineMemoryBytes, "trusted baseline memory"),
      observedMs: positiveNumber(item.observedMs, "trusted observed time"),
      observedMemoryBytes: positiveNumber(item.observedMemoryBytes, "trusted observed memory"),
      measurementPairs: positiveNumber(item.measurementPairs, "trusted measurement pairs"),
    };
  });
  if (
    phases.length !== REQUIRED_PHASES.length ||
    new Set(phases.map((phase) => phase.name)).size !== phases.length ||
    REQUIRED_PHASES.some((name) => !phases.some((phase) => phase.name === name))
  )
    throw new Error("trusted performance phases incomplete or duplicated");
  return {
    environment: text(value.environment, "trusted environment"),
    conditionId: text(value.conditionId, "trusted condition"),
    phases,
  };
}
