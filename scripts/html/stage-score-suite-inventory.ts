import type { JsonValue } from "./dynamic-state";
import type { CatalogCase } from "./feature-catalog";
import { requiredTuples } from "./stage-score-suite-catalog";
import type { StageScoreSuiteCondition, TrustedSuiteCondition } from "./stage-score-suite-types";
import {
  assertExactConditionId,
  record,
  records,
  sameViewport,
  tupleKey,
} from "./stage-score-suite-values";

export function assertTrustedConditionInventory(
  conditions: TrustedSuiteCondition[],
  catalog: { scriptCases: CatalogCase[]; visualAspects: CatalogCase[] },
): void {
  const ids = new Set<string>();
  const receiptHashes = new Set<string>();
  for (const condition of conditions) {
    if (ids.has(condition.conditionId))
      throw new Error(`duplicate trusted plan condition: ${condition.conditionId}`);
    ids.add(condition.conditionId);
    if (receiptHashes.has(condition.chromeReceiptSha256))
      throw new Error(`reused Chrome raw receipt SHA: ${condition.conditionId}`);
    receiptHashes.add(condition.chromeReceiptSha256);
  }
  const required = requiredTuples(catalog);
  const tuples = new Set(
    conditions.map((condition) => tupleKey(condition.caseId, condition.state, condition.viewport)),
  );
  if (tuples.size !== conditions.length) throw new Error("duplicate trusted plan tuple");
  for (const tuple of required)
    if (!tuples.has(tuple)) throw new Error(`missing trusted plan tuple: ${tuple}`);
}

export function assertManifestTuple(
  manifest: { [key: string]: JsonValue },
  condition: StageScoreSuiteCondition,
  name: string,
): void {
  const images = records(manifest.images, `${name} images`);
  if (images.length === 0) throw new Error(`${name} images are empty`);
  const performance = record(manifest.performance, `${name} performance`);
  if (performance.conditionId !== condition.conditionId)
    throw new Error(`${name} performance condition differs: ${condition.conditionId}`);
  for (const image of images) {
    if (
      image.caseId !== condition.caseId ||
      image.state !== condition.state ||
      !sameViewport(image.viewport, condition.viewport)
    )
      throw new Error(`${name} image tuple differs: ${condition.conditionId}`);
  }
}

export function assertConditionInventory(
  conditions: StageScoreSuiteCondition[],
  catalog: { scriptCases: CatalogCase[]; visualAspects: CatalogCase[] },
): void {
  const ids = new Set<string>();
  const receiptHashes = new Set<string>();
  for (const condition of conditions) {
    if (ids.has(condition.conditionId))
      throw new Error(`duplicate suite condition: ${condition.conditionId}`);
    ids.add(condition.conditionId);
  }
  const required = requiredTuples(catalog);
  const tuples = new Set<string>();
  for (const condition of conditions) {
    const tuple = tupleKey(condition.caseId, condition.state, condition.viewport);
    if (!required.has(tuple)) throw new Error(`unrecognized suite tuple: ${tuple}`);
    if (tuples.has(tuple)) throw new Error(`duplicate suite tuple: ${tuple}`);
    assertExactConditionId(condition.conditionId, tuple, "suite");
    tuples.add(tuple);
  }
  for (const tuple of required)
    if (!tuples.has(tuple)) throw new Error(`missing suite tuple: ${tuple}`);
  for (const condition of conditions) {
    if (receiptHashes.has(condition.rawKrrReportSha256))
      throw new Error(`reused KRR raw receipt SHA: ${condition.conditionId}`);
    receiptHashes.add(condition.rawKrrReportSha256);
  }
}
