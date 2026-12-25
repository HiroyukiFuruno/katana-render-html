import fs from "node:fs";
import path from "node:path";
import { assertCatalogManifestBinaryProof } from "./catalog-capture-binary";
import { stableJson } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import type { PinnedProbeFile } from "./fidelity-acceptance-cli-types";
import { sha256File } from "./reference-capture";
import {
  assertCatalogStage90ConditionPlan,
  type validateCatalogRawStage90Captures,
} from "./stage-score-suite";

export function readPinnedJsonRecord(
  filePath: string,
  expectedSha256: string,
): { [key: string]: JsonValue } {
  if (
    path.resolve(filePath) !== filePath ||
    fs.realpathSync(filePath) !== filePath ||
    fs.lstatSync(filePath).isSymbolicLink() ||
    !fs.statSync(filePath).isFile() ||
    sha256File(filePath) !== expectedSha256
  )
    throw new Error("font receipt physical pin differs");
  return jsonRecord(JSON.parse(fs.readFileSync(filePath, "utf8")) as JsonValue, "font receipt");
}

export function sameJson(left: JsonValue | undefined, right: JsonValue | undefined): boolean {
  return left !== undefined && right !== undefined && stableJson(left) === stableJson(right);
}

export function hasNoStringReasons(value: JsonValue | undefined): boolean {
  return Array.isArray(value) && value.length === 0;
}

export function sameConditionOrder(
  rows: readonly { [key: string]: JsonValue }[],
  expected: readonly string[],
): boolean {
  return (
    rows.length === expected.length &&
    rows.every((row, index) => row.conditionId === expected[index])
  );
}

export function validateProbeFile(
  value: JsonValue | undefined,
  name: string,
  withSize: boolean,
): PinnedProbeFile {
  const pin = jsonRecord(value ?? null, name);
  const filePath = jsonText(pin.path, `${name} path`);
  const checksum = jsonText(pin.sha256, `${name} SHA`);
  const resolved = path.resolve(filePath);
  if (
    resolved !== filePath ||
    fs.realpathSync(filePath) !== filePath ||
    !fs.statSync(filePath).isFile()
  )
    throw new Error(`${name} is not a canonical regular file`);
  if (sha256File(filePath) !== checksum) throw new Error(`${name} SHA differs`);
  if (withSize) {
    const size = pin.sizeBytes;
    if (
      typeof size !== "number" ||
      !Number.isSafeInteger(size) ||
      size < 0 ||
      size !== fs.statSync(filePath).size
    )
      throw new Error(`${name} size differs`);
    return { path: filePath, sha256: checksum, size };
  }
  return { path: filePath, sha256: checksum };
}

export function readCatalogChromeInputs(captureManifestPath: string, conditionPlanPath: string) {
  const manifestPath = fs.realpathSync(captureManifestPath);
  const planPath = fs.realpathSync(conditionPlanPath);
  const manifestSha256 = sha256File(manifestPath);
  const planSha256 = sha256File(planPath);
  const plan = assertCatalogStage90ConditionPlan(
    JSON.parse(fs.readFileSync(planPath, "utf8")) as JsonValue,
  );
  const manifest = jsonRecord(
    JSON.parse(fs.readFileSync(manifestPath, "utf8")) as JsonValue,
    "capture manifest",
  );
  assertCatalogManifestBinaryProof(manifest);
  if (
    manifest.profile !== "catalog-stage90-captures" ||
    manifest.acceptance !== false ||
    manifest.planPath !== planPath ||
    manifest.planSha256 !== planSha256 ||
    manifest.catalogPath !== plan.catalogPath ||
    manifest.catalogSha256 !== plan.catalogSha256
  )
    throw new Error("catalog Chrome capture manifest/plan binding differs");
  return {
    manifest,
    manifestPath,
    manifestSha256,
    plan,
    planPath,
    planSha256,
  };
}

export function validatedCatalogScoreCondition(
  capture: { [key: string]: JsonValue },
  score: ReturnType<typeof validateCatalogRawStage90Captures>[number],
): JsonValue {
  if (capture.status !== "captured")
    throw new Error(`catalog capture is not verified: ${score.conditionId}`);
  const capturePath = path.resolve(jsonText(capture.chromeCapturePath, "Chrome capture path"));
  const receiptPath = path.resolve(jsonText(capture.chromeReceiptPath, "Chrome receipt path"));
  if (
    capturePath !== score.chromeCapturePath ||
    jsonText(capture.chromeCaptureSha256, "Chrome capture SHA") !== score.chromeCaptureSha256 ||
    receiptPath !== score.chromeReceiptPath ||
    jsonText(capture.chromeReceiptSha256, "Chrome receipt SHA") !== score.chromeReceiptSha256 ||
    path.resolve(jsonText(capture.krrCapturePath, "KRR capture path")) !== score.krrCapturePath ||
    jsonText(capture.krrCaptureSha256, "KRR capture SHA") !== score.krrCaptureSha256
  )
    throw new Error(`catalog capture score binding differs: ${score.conditionId}`);
  return {
    conditionId: score.conditionId,
    capturePath,
    captureSha256: score.chromeCaptureSha256,
    captureSize: fs.statSync(capturePath).size,
    receiptPath,
    receiptSha256: score.chromeReceiptSha256,
    receiptSize: fs.statSync(receiptPath).size,
    krrCapturePath: score.krrCapturePath,
    krrCaptureSha256: score.krrCaptureSha256,
    krrCaptureSize: fs.statSync(score.krrCapturePath).size,
    score: score.score,
    rmseScore: score.rmseScore,
    maeScore: score.maeScore,
    state: score.state,
  } as unknown as JsonValue;
}

export function jsonRecord(value: JsonValue, name: string): { [key: string]: JsonValue } {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error(`invalid ${name}`);
  return value;
}

export function jsonText(value: JsonValue | undefined, name: string): string {
  if (typeof value !== "string" || value.length === 0) throw new Error(`invalid ${name}`);
  return value;
}
