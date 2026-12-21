import fs from "node:fs";
import path from "node:path";
import { assertCatalogManifestBinaryProof } from "./catalog-capture-binary";
import { stableJson } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import type { ImageComparisonSession } from "./image-comparison-session";
import { sha256File } from "./reference-capture";
import {
  assertStrictHtml84ChromeReceipt,
  assertStrictHtml84KrrReceipt,
  type ChromeEvidenceValidation,
  type Html84ConditionIdentity,
  STAGE90_THRESHOLD,
} from "./stage-score";
import type {
  CatalogRawStage90Result,
  CatalogStage90ConditionPlan,
} from "./stage-score-suite-types";
import { record, records, sha, text } from "./stage-score-suite-values";

export function assertRawCaptureManifest(
  manifest: { [key: string]: JsonValue },
  plan: CatalogStage90ConditionPlan,
  planPathValue: string,
): void {
  const planPath = fs.realpathSync(planPathValue);
  const binaryPath = path.resolve(text(manifest.binaryPath, "capture binary path"));
  assertCatalogManifestBinaryProof(manifest);
  if (
    manifest.profile !== "catalog-stage90-captures" ||
    manifest.threshold !== STAGE90_THRESHOLD ||
    manifest.acceptance !== false ||
    path.resolve(text(manifest.catalogPath, "capture catalog path")) !== plan.catalogPath ||
    manifest.catalogSha256 !== plan.catalogSha256 ||
    path.resolve(text(manifest.planPath, "capture plan path")) !== planPath ||
    manifest.planSha256 !== sha256File(planPath) ||
    path.resolve(text(manifest.catalogPath, "capture catalog path")) !==
      path.resolve("tests/fixtures/html/feature-catalog.json") ||
    fs.realpathSync(binaryPath) !== binaryPath ||
    sha256File(binaryPath) !== sha(text(manifest.binarySha256, "capture binary SHA"))
  )
    throw new Error("catalog raw capture manifest identity differs");
}

export function validateRawCaptureCondition(
  condition: CatalogStage90ConditionPlan["conditions"][number],
  capture: { [key: string]: JsonValue },
  manifest: { [key: string]: JsonValue },
  nonces: Set<string>,
  comparisonSession: ImageComparisonSession,
  evidence?: ChromeEvidenceValidation,
): CatalogRawStage90Result {
  assertRawCaptureTuple(condition, capture, manifest);
  const identity = rawCaptureIdentity(condition, manifest);
  const krr = assertStrictHtml84KrrReceipt(
    text(capture.krrReportPath, "KRR raw report path"),
    sha(text(capture.krrReportSha256, "KRR raw report SHA")),
    identity,
  );
  if (nonces.has(krr.executionNonce))
    throw new Error(`reused KRR execution nonce: ${condition.conditionId}`);
  nonces.add(krr.executionNonce);
  const chromeReceiptPath = text(capture.chromeReceiptPath, "Chrome receipt path");
  const chromeReceiptSha256 = sha(text(capture.chromeReceiptSha256, "Chrome receipt SHA"));
  const chrome = assertStrictHtml84ChromeReceipt(
    chromeReceiptPath,
    chromeReceiptSha256,
    identity,
    evidence,
  );
  if (stableJson(krr.state) !== stableJson(chrome.state))
    throw new Error(`independent raw semantic state differs: ${condition.conditionId}`);
  assertCaptureBindings(capture, krr, chrome, condition.conditionId);
  const score = compareRawImagePair(chrome, krr, comparisonSession);
  if (!score.passed)
    throw new Error(`independent raw image score is below 90: ${condition.conditionId}`);
  return {
    conditionId: condition.conditionId,
    krrCapturePath: krr.capturePath,
    krrCaptureSha256: krr.captureSha256,
    chromeCapturePath: chrome.capturePath,
    chromeCaptureSha256: chrome.captureSha256,
    chromeReceiptPath: path.resolve(chromeReceiptPath),
    chromeReceiptSha256,
    score: score.score,
    rmseScore: score.rmseScore,
    maeScore: score.maeScore,
    state: chrome.state,
  };
}

function compareRawImagePair(
  chrome: ReturnType<typeof assertStrictHtml84ChromeReceipt>,
  krr: ReturnType<typeof assertStrictHtml84KrrReceipt>,
  comparisonSession: ImageComparisonSession,
) {
  return comparisonSession.compare(chrome.capturePath, krr.capturePath, STAGE90_THRESHOLD);
}

function assertRawCaptureTuple(
  condition: CatalogStage90ConditionPlan["conditions"][number],
  capture: { [key: string]: JsonValue },
  manifest: { [key: string]: JsonValue },
): void {
  if (capture.status !== "captured")
    throw new Error(`catalog raw capture is not verified: ${condition.conditionId}`);
  assertCatalogCaptureIdentity(
    condition,
    capture,
    text(manifest.binarySha256, "capture binary SHA"),
  );
  const fontObservation = record(capture.fontIdentityObservation, "font identity observation");
  if (
    capture.fontIdentityRequestConditionId !== condition.conditionId ||
    fontObservation.status !== "observed" ||
    records(fontObservation.unknownReasons, "font identity unknown reasons").length !== 0
  )
    throw new Error(`catalog raw capture tuple differs: ${condition.conditionId}`);
}

export function assertCatalogCaptureIdentity(
  condition: CatalogStage90ConditionPlan["conditions"][number],
  capture: { [key: string]: JsonValue },
  binarySha256: string,
): void {
  if (
    capture.conditionId !== condition.conditionId ||
    capture.caseId !== condition.caseId ||
    capture.state !== condition.state ||
    capture.operationKind !== condition.operationKind ||
    capture.targetSelector !== condition.targetSelector ||
    capture.sourceSha256 !== condition.sourceSha256 ||
    capture.binarySha256 !== binarySha256 ||
    stableJson(capture.viewport as JsonValue) !==
      stableJson({
        width: condition.viewport.width,
        height: condition.viewport.height,
        scale: condition.viewport.scale,
      })
  )
    throw new Error(`catalog raw capture identity differs: ${condition.conditionId}`);
}

function rawCaptureIdentity(
  condition: CatalogStage90ConditionPlan["conditions"][number],
  manifest: { [key: string]: JsonValue },
): Html84ConditionIdentity {
  return {
    conditionId: condition.conditionId,
    caseId: condition.caseId,
    state: condition.state,
    operationKind: condition.operationKind,
    ...(condition.targetSelector ? { targetSelector: condition.targetSelector } : {}),
    viewport: condition.viewport,
    sourceSha256: condition.sourceSha256,
    binarySha256: sha(text(manifest.binarySha256, "capture binary SHA")),
  };
}

function assertCaptureBindings(
  capture: { [key: string]: JsonValue },
  krr: ReturnType<typeof assertStrictHtml84KrrReceipt>,
  chrome: ReturnType<typeof assertStrictHtml84ChromeReceipt>,
  conditionId: string,
): void {
  if (
    path.resolve(text(capture.krrCapturePath, "KRR capture path")) !== krr.capturePath ||
    sha(text(capture.krrCaptureSha256, "KRR capture SHA")) !== krr.captureSha256 ||
    path.resolve(text(capture.chromeCapturePath, "Chrome capture path")) !== chrome.capturePath ||
    sha(text(capture.chromeCaptureSha256, "Chrome capture SHA")) !== chrome.captureSha256 ||
    stableJson(capture.chromeState as JsonValue) !== stableJson(chrome.state)
  )
    throw new Error(`catalog raw capture receipt binding differs: ${conditionId}`);
}
