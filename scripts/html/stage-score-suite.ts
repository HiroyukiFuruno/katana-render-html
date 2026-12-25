import fs from "node:fs";
import path from "node:path";
import {
  assertCatalogProducerContext,
  sameCatalogProducerContext,
} from "./catalog-capture-producer-context";
import type { JsonValue } from "./dynamic-state";
import { assertCatalogComplete, loadFeatureCatalog } from "./feature-catalog";
import { ImageComparisonSession } from "./image-comparison-session";
import { sha256File } from "./reference-capture";
import { ChromeEvidenceValidation } from "./stage-score";
import { assertRawCaptureManifest, validateRawCaptureCondition } from "./stage-score-suite-capture";
import { assertCondition } from "./stage-score-suite-evidence";
import {
  assertConditionInventory,
  assertTrustedConditionInventory,
} from "./stage-score-suite-inventory";
import { parseCandidateCondition, parseTrustedCondition } from "./stage-score-suite-parse";
import { assertCatalogStage90ConditionPlan } from "./stage-score-suite-plan";
import {
  assertCurrentBinaryIdentity,
  assertReusableFontEnvironment,
  inspectRawCaptureConditions,
} from "./stage-score-suite-reuse";
import type {
  CatalogRawStage90Result,
  CatalogRawStage90ReuseContext,
  CatalogRawStage90ReuseResult,
} from "./stage-score-suite-types";
import { record, records, text } from "./stage-score-suite-values";

export { assertCatalogCaptureIdentity } from "./stage-score-suite-capture";
export { requiredStageScoreTuples } from "./stage-score-suite-catalog";
export {
  assertCatalogStage90ConditionPlan,
  createCatalogStage90ConditionPlan,
} from "./stage-score-suite-plan";
export type {
  CatalogRawStage90Result,
  CatalogRawStage90ReuseContext,
  CatalogRawStage90ReuseResult,
  CatalogStage90ConditionPlan,
  StageScoreSuiteCondition,
  StageScoreSuiteManifest,
} from "./stage-score-suite-types";

export function validateCatalogRawStage90Captures(
  manifestValue: JsonValue,
  planValue: JsonValue,
  planPathValue: string,
  catalogPath = "tests/fixtures/html/feature-catalog.json",
  evidence = new ChromeEvidenceValidation(),
): CatalogRawStage90Result[] {
  const manifest = record(manifestValue, "catalog stage90 capture manifest");
  const plan = assertCatalogStage90ConditionPlan(planValue, catalogPath);
  assertRawCaptureManifest(manifest, plan, planPathValue);
  const captures = records(manifest.conditions, "catalog raw captures");
  const byId = new Map(
    captures.map((capture) => [text(capture.conditionId, "capture condition id"), capture]),
  );
  if (captures.length !== plan.conditions.length || byId.size !== captures.length)
    throw new Error("catalog raw capture coverage is incomplete or duplicated");
  const nonces = new Set<string>();
  const comparisonSession = new ImageComparisonSession();
  const results = plan.conditions.map((condition) => {
    const capture = byId.get(condition.conditionId);
    if (!capture) throw new Error(`catalog raw capture is missing: ${condition.conditionId}`);
    return validateRawCaptureCondition(
      condition,
      capture,
      manifest,
      nonces,
      comparisonSession,
      evidence,
    );
  });
  evidence.verifyUnchanged();
  return results;
}

/** Diagnostic only: identifies captured conditions safe to re-use for the current run. */
export function inspectCatalogRawStage90Reuse(
  manifestValue: JsonValue,
  planValue: JsonValue,
  context: CatalogRawStage90ReuseContext,
  catalogPath = "tests/fixtures/html/feature-catalog.json",
): CatalogRawStage90ReuseResult {
  const plan = assertCatalogStage90ConditionPlan(planValue, catalogPath);
  const planIds = plan.conditions.map((condition) => condition.conditionId);
  const rejectAll = (reason: string): CatalogRawStage90ReuseResult => ({
    reusableConditionIds: [],
    rejected: planIds.map((conditionId) => ({ conditionId, reason })),
  });
  try {
    const manifest = record(manifestValue, "catalog stage90 capture manifest");
    const capturedPlanPath = text(manifest.planPath, "capture plan path");
    assertRawCaptureManifest(manifest, plan, capturedPlanPath);
    const capturedContext = assertCatalogProducerContext(manifest.producerContext);
    assertReusableFontEnvironment(capturedContext, "captured");
    assertReusableFontEnvironment(context.producerContext, "current");
    if (!sameCatalogProducerContext(manifest.producerContext, context.producerContext))
      return rejectAll("capture producer context differs");
    if (
      sha256File(fs.realpathSync(context.planPath)) !==
      sha256File(fs.realpathSync(capturedPlanPath))
    )
      return rejectAll("current plan identity differs");
    assertCurrentBinaryIdentity(manifest, context.binaryPath);
    const currentChromePath = fs.realpathSync(context.chromeExecutablePath);
    const currentChromeSha256 = sha256File(currentChromePath);
    if (currentChromeSha256 !== context.chromeExecutableSha256)
      return rejectAll("current Chrome executable identity differs");
    const capturedChromeRuntimeVersion = text(
      manifest.chromeRuntimeVersion,
      "capture Chrome runtime version",
    );
    if (capturedChromeRuntimeVersion !== context.chromeRuntimeVersion)
      return rejectAll("current Chrome runtime version differs");
    const captures = records(manifest.conditions, "catalog raw captures");
    const byId = new Map(
      captures.map((capture) => [text(capture.conditionId, "capture condition id"), capture]),
    );
    if (captures.length !== plan.conditions.length || byId.size !== captures.length)
      return rejectAll("capture inventory is incomplete or duplicated");
    return inspectRawCaptureConditions(
      plan,
      manifest,
      byId,
      currentChromePath,
      context.chromeExecutableSha256,
    );
  } catch (error) {
    return rejectAll(error instanceof Error ? error.message : String(error));
  }
}

export function assertStageScoreSuite(
  value: JsonValue,
  trustedSuitePlan: JsonValue,
  catalogPath = "tests/fixtures/html/feature-catalog.json",
): void {
  const suite = record(value, "stage score suite");
  if (suite.profile !== "stage90-suite" || suite.threshold !== 90 || suite.acceptance !== false)
    throw new Error("invalid stage score suite profile");
  if (path.resolve(text(suite.catalogPath, "catalog path")) !== path.resolve(catalogPath))
    throw new Error("suite catalog path differs");
  if (sha256File(path.resolve(catalogPath)) !== text(suite.catalogSha256, "catalog SHA"))
    throw new Error("suite catalog SHA differs");
  const catalog = loadFeatureCatalog(catalogPath);
  assertCatalogComplete(catalog);
  const conditions = records(suite.conditions, "suite conditions").map(parseCandidateCondition);
  const trustedPlan = record(trustedSuitePlan, "trusted suite plan");
  if (trustedPlan.profile !== "stage90-trusted-plan")
    throw new Error("invalid trusted suite plan profile");
  const trustedConditions = records(trustedPlan.conditions, "trusted plan conditions").map(
    parseTrustedCondition,
  );
  assertConditionInventory(conditions, catalog);
  assertTrustedConditionInventory(trustedConditions, catalog);
  const executionNonces = new Set<string>();
  const comparisonSession = new ImageComparisonSession();
  for (const condition of conditions) {
    const trusted = trustedConditions.find((item) => item.conditionId === condition.conditionId);
    if (!trusted) throw new Error(`missing trusted condition: ${condition.conditionId}`);
    assertCondition(condition, trusted, catalog, executionNonces, comparisonSession);
  }
}
