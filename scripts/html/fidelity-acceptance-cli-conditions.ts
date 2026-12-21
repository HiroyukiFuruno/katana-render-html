import type { FontInstanceSetDifference } from "./catalog-font-equivalence";
import type { JsonValue } from "./dynamic-state";
import { jsonText } from "./fidelity-acceptance-cli-files";
import {
  assertFontIdentityRequestBinding,
  compareFontIdentityReceipts,
} from "./fidelity-acceptance-cli-identity";
import type { CatalogFontProbeValidation } from "./fidelity-acceptance-cli-types";
import type { ChromeEvidenceValidation } from "./stage-score";

export type FontIdentityConditionIndex = {
  captures: Map<string, { [key: string]: JsonValue }>;
  requests: Map<string, { [key: string]: JsonValue }>;
  responses: Map<string, { [key: string]: JsonValue }>;
};

export function rejectAllFontConditions(conditionIds: readonly string[], reason: string) {
  return {
    established: false,
    rejected: conditionIds.map((conditionId) => ({ conditionId, reason })),
  };
}

export function indexFontIdentityConditions(
  captures: readonly { [key: string]: JsonValue }[],
  probe: CatalogFontProbeValidation,
): FontIdentityConditionIndex {
  return {
    captures: indexFontIdentityRows(captures, "capture"),
    requests: indexFontIdentityRows(probe.requestCaptures, "request"),
    responses: indexFontIdentityRows(probe.responseCaptures, "response"),
  };
}

function indexFontIdentityRows(
  rows: readonly { [key: string]: JsonValue }[],
  label: string,
): Map<string, { [key: string]: JsonValue }> {
  const result = new Map<string, { [key: string]: JsonValue }>();
  for (const row of rows) {
    const conditionId = jsonText(row.conditionId, `${label} condition id`);
    if (result.has(conditionId)) throw new Error(`${label} conditions are duplicated`);
    result.set(conditionId, row);
  }
  return result;
}

export function validateFontIdentityCondition(
  conditionId: string,
  capture: { [key: string]: JsonValue },
  requestCapture: { [key: string]: JsonValue },
  responseCapture: { [key: string]: JsonValue },
  probe: CatalogFontProbeValidation,
  reportInstanceDifference?: (difference: FontInstanceSetDifference) => void,
  evidence?: ChromeEvidenceValidation,
): string | null {
  try {
    assertFontIdentityRequestBinding(conditionId, capture, requestCapture, responseCapture, probe);
    const reason = compareFontIdentityReceipts(
      conditionId,
      capture,
      requestCapture,
      responseCapture,
      reportInstanceDifference,
      evidence,
    );
    return reason;
  } catch (error) {
    return error instanceof Error ? error.message : "font identity is invalid";
  }
}
