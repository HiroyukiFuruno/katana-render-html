import fs from "node:fs";
import type { CatalogCaptureProducerContext } from "./catalog-capture-producer-context";
import type { JsonValue } from "./dynamic-state";
import { ImageComparisonSession } from "./image-comparison-session";
import { sha256File } from "./reference-capture";
import { validateRawCaptureCondition } from "./stage-score-suite-capture";
import type {
  CatalogRawStage90ReuseResult,
  CatalogStage90ConditionPlan,
} from "./stage-score-suite-types";
import { record, sha, text } from "./stage-score-suite-values";

export function assertReusableFontEnvironment(
  value: CatalogCaptureProducerContext,
  label: string,
): void {
  if (!value.fontEnvironment?.cacheable)
    throw new Error(`${label} font environment is unavailable for cache reuse`);
}

export function inspectRawCaptureConditions(
  plan: CatalogStage90ConditionPlan,
  manifest: { [key: string]: JsonValue },
  captures: Map<string, { [key: string]: JsonValue }>,
  currentChromePath: string,
  currentChromeSha256: string,
): CatalogRawStage90ReuseResult {
  const nonces = new Set<string>();
  const comparisonSession = new ImageComparisonSession();
  const reusableConditionIds: string[] = [];
  const rejected: Array<{ conditionId: string; reason: string }> = [];
  for (const condition of plan.conditions) {
    const capture = captures.get(condition.conditionId);
    if (!capture) {
      rejected.push({ conditionId: condition.conditionId, reason: "capture is missing" });
      continue;
    }
    try {
      validateRawCaptureCondition(condition, capture, manifest, nonces, comparisonSession);
      assertCurrentChromeIdentity(capture, currentChromePath, currentChromeSha256);
      reusableConditionIds.push(condition.conditionId);
    } catch (error) {
      rejected.push({
        conditionId: condition.conditionId,
        reason: error instanceof Error ? error.message : String(error),
      });
    }
  }
  return { reusableConditionIds, rejected };
}

export function assertCurrentBinaryIdentity(
  manifest: { [key: string]: JsonValue },
  currentBinaryPathValue: string,
): void {
  const manifestPath = fs.realpathSync(text(manifest.binaryPath, "capture binary path"));
  const currentPath = fs.realpathSync(currentBinaryPathValue);
  if (
    manifestPath !== currentPath ||
    sha256File(currentPath) !== sha(text(manifest.binarySha256, "capture binary SHA"))
  )
    throw new Error("current binary identity differs");
}

function assertCurrentChromeIdentity(
  capture: { [key: string]: JsonValue },
  currentChromePath: string,
  currentChromeSha256: string,
): void {
  const receiptPath = text(capture.chromeReceiptPath, "Chrome receipt path");
  const receipt = record(JSON.parse(fs.readFileSync(receiptPath, "utf8")), "Chrome raw receipt");
  const receiptPathValue = fs.realpathSync(
    text(receipt.browserExecutablePath, "Chrome executable"),
  );
  if (
    receiptPathValue !== currentChromePath ||
    text(receipt.browserExecutableSha256, "Chrome executable SHA") !== currentChromeSha256
  )
    throw new Error("current Chrome executable identity differs");
}
