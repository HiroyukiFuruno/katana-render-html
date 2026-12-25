import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { loadFeatureCatalog } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import { requiredStageScoreTuples } from "./stage-score-suite";
import { conditionFixture } from "./stage-score-suite_test_condition-fixtures";
import { type JsonObject, viewports } from "./stage-score-suite_test_types";

export function suiteFixture(): {
  value: JsonObject;
  trustedPlan: JsonObject;
  cleanup: () => void;
} {
  const temporary = fs.mkdtempSync(path.resolve("tmp/stage-score-suite-"));
  const binaryPath = path.join(temporary, "test-binary.bin");
  fs.writeFileSync(binaryPath, "stage score suite test binary");
  const binarySha = sha256File(binaryPath);
  const sourceRoot = path.resolve("tests/fixtures/html");
  const catalog = loadFeatureCatalog();
  const conditions: JsonObject[] = [];
  const trustedConditions: JsonObject[] = [];
  const operations = requiredStageScoreTuples(catalog);
  fs.writeFileSync(path.join(temporary, "font-bytes.bin"), "selected font bytes");
  fs.writeFileSync(path.join(temporary, "resource-bytes.bin"), "loaded resource bytes");
  let index = 0;
  for (const entry of [...catalog.visualAspects, ...catalog.scriptCases]) {
    const states =
      entry.mode === "script"
        ? [entry.expectedStateId as string]
        : (entry.boundaryStates as string[]);
    for (const state of states) {
      for (const viewport of viewports) {
        const condition = conditionFixture(
          entry,
          state,
          viewport,
          index,
          temporary,
          sourceRoot,
          binaryPath,
          binarySha,
          operations,
        );
        conditions.push(condition.candidate);
        trustedConditions.push(condition.trusted);
        index += 1;
      }
    }
  }
  const catalogPath = path.resolve("tests/fixtures/html/feature-catalog.json");
  return {
    value: {
      profile: "stage90-suite",
      threshold: 90,
      acceptance: false,
      catalogPath,
      catalogSha256: sha256File(catalogPath),
      conditions,
    },
    trustedPlan: {
      profile: "stage90-trusted-plan",
      conditions: trustedConditions,
    },
    cleanup: () => fs.rmSync(temporary, { recursive: true, force: true }),
  };
}

export function objectConditions(value: JsonObject): JsonObject[] {
  const conditions = value.conditions;
  if (!Array.isArray(conditions)) throw new Error("missing conditions");
  return conditions.map((condition) => {
    if (typeof condition !== "object" || condition === null || Array.isArray(condition))
      throw new Error("invalid condition");
    return condition as JsonObject;
  });
}

export function rawCaptureCondition(
  condition: JsonObject,
  trusted: JsonObject | undefined,
): JsonObject {
  if (!trusted) throw new Error("missing trusted fixture condition");
  const stage = condition.candidate as JsonObject;
  const image = firstImage(stage.images);
  const chromeReceiptPath = requiredString(trusted.chromeReceiptPath, "Chrome receipt path");
  const receipt = JSON.parse(fs.readFileSync(chromeReceiptPath, "utf8")) as JsonObject;
  return {
    conditionId: requiredString(condition.conditionId, "condition ID"),
    caseId: requiredString(condition.caseId, "case ID"),
    state: requiredString(condition.state, "condition state"),
    ...(condition.targetSelector ? { targetSelector: condition.targetSelector } : {}),
    operationKind: requiredString(condition.operationKind, "operation kind"),
    viewport: requiredValue(condition.viewport, "condition viewport"),
    sourceSha256: requiredString(condition.sourceSha256, "condition source SHA"),
    binarySha256: requiredString(condition.binarySha256, "binary SHA"),
    status: "captured",
    fontIdentityRequestConditionId: requiredString(condition.conditionId, "condition ID"),
    fontIdentityObservation: { status: "observed", unknownReasons: [] },
    fontReadiness: requiredValue(receipt.fontReadiness, "font readiness"),
    krrReportPath: requiredString(condition.rawKrrReportPath, "KRR report path"),
    krrReportSha256: requiredString(condition.rawKrrReportSha256, "KRR report SHA"),
    krrCapturePath: requiredString(image.candidatePath, "KRR capture path"),
    krrCaptureSha256: requiredString(image.candidateSha256, "KRR capture SHA"),
    chromeCapturePath: requiredString(receipt.capturePath, "Chrome capture path"),
    chromeCaptureSha256: requiredString(receipt.captureSha256, "Chrome capture SHA"),
    chromeReceiptPath,
    chromeReceiptSha256: requiredString(trusted.chromeReceiptSha256, "Chrome receipt SHA"),
    chromeState: requiredValue(receipt.state, "Chrome state"),
  };
}

function requiredValue(value: JsonValue | undefined, label: string): JsonValue {
  if (value === undefined) throw new Error(`${label} is missing`);
  return value;
}

export function requiredString(value: JsonValue | undefined, label: string): string {
  if (typeof value !== "string") throw new Error(`${label} is missing`);
  return value;
}

function firstImage(value: JsonValue | undefined): JsonObject {
  if (!Array.isArray(value) || value.length === 0) throw new Error("missing candidate image");
  const image = value[0];
  if (typeof image !== "object" || image === null || Array.isArray(image))
    throw new Error("invalid candidate image");
  return image as JsonObject;
}
