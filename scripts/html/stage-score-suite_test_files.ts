import fs from "node:fs";
import type { JsonValue } from "./dynamic-state";
import type { rawCaptureFixture } from "./stage-score-suite_test_capture-fixtures";
import { objectConditions, requiredString } from "./stage-score-suite_test_fixtures";
import type { JsonObject } from "./stage-score-suite_test_types";

export function captureForCondition(
  fixture: ReturnType<typeof rawCaptureFixture>,
  condition: JsonObject,
): JsonObject {
  const conditionId = requiredString(condition.conditionId, "condition ID");
  const capture = objectConditions(fixture.manifest).find(
    (candidate) => candidate.conditionId === conditionId,
  );
  if (!capture) throw new Error(`missing raw fixture row: ${conditionId}`);
  return capture;
}

export function readJsonObject(filePath: string): JsonObject {
  const value = JSON.parse(fs.readFileSync(filePath, "utf8")) as JsonValue;
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error("fixture JSON is not an object");
  return value;
}

export function requireJsonObject(value: JsonValue | undefined, label: string): JsonObject {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error(`${label} is not an object`);
  return value;
}

export function writePinnedJson(value: JsonObject, filePath: string): void {
  fs.writeFileSync(filePath, `${JSON.stringify(value)}\n`);
}

export function writePinnedManifest(
  fixture: ReturnType<typeof rawCaptureFixture>,
  manifestPath: string,
): string {
  writePinnedJson(fixture.manifest, manifestPath);
  return manifestPath;
}
