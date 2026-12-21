import fs from "node:fs";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import {
  type FontIdentityConditionIndex,
  indexFontIdentityConditions,
  rejectAllFontConditions,
  validateFontIdentityCondition,
} from "./fidelity-acceptance-cli-conditions";
import {
  jsonRecord,
  jsonText,
  sameConditionOrder,
  validateProbeFile,
} from "./fidelity-acceptance-cli-files";
import type { CatalogFontProbeValidation } from "./fidelity-acceptance-cli-types";
import type { ChromeEvidenceValidation } from "./stage-score";

export function validateCatalogFontProbe(manifest: {
  [key: string]: JsonValue;
}): CatalogFontProbeValidation {
  const probe = jsonRecord(manifest.fontIdentityProbe ?? null, "font identity probe pins");
  const request = validateProbeFile(probe.request, "font identity request", true);
  const response = validateProbeFile(probe.response, "font identity response", true);
  const binary = validateProbeFile(probe.binary, "font identity probe binary", false);
  const requestBody = jsonRecord(
    JSON.parse(
      fs.readFileSync(jsonText(request.path, "font identity request path"), "utf8"),
    ) as JsonValue,
    "font identity request",
  );
  if (requestBody.schema !== "krr-chrome-font-identity-request-v1")
    throw new Error("font identity request schema is invalid");
  const requestCaptures = jsonRecords(requestBody.captures, "font identity request captures");
  const responseBody = jsonRecord(
    JSON.parse(
      fs.readFileSync(jsonText(response.path, "font identity response path"), "utf8"),
    ) as JsonValue,
    "font identity response",
  );
  if (
    responseBody.schema !== "krr-chrome-font-identity-response-v1" ||
    responseBody.requestSha256 !== jsonText(request.sha256, "font identity request SHA")
  )
    throw new Error("font identity response does not bind its request");
  const report = {
    request,
    response,
    binary,
    inventoryMethod: jsonText(responseBody.inventoryMethod, "font inventory method"),
    inventoryLimit: jsonText(responseBody.inventoryLimit, "font inventory limit"),
  } as unknown as JsonValue;
  return {
    report,
    request,
    response,
    requestCaptures,
    responseCaptures: jsonRecords(responseBody.captures, "font identity response captures"),
  };
}

export function validateCatalogFontEquivalence(
  conditionIds: readonly string[],
  captures: readonly { [key: string]: JsonValue }[],
  probe: CatalogFontProbeValidation,
  evidence: ChromeEvidenceValidation,
): { established: boolean; rejected: Array<{ conditionId: string; reason: string }> } {
  const rejected: Array<{ conditionId: string; reason: string }> = [];
  if (conditionIds.length !== 84 || new Set(conditionIds).size !== conditionIds.length)
    return rejectAllFontConditions(conditionIds, "condition plan is incomplete or duplicated");
  let indexed: FontIdentityConditionIndex;
  try {
    indexed = indexFontIdentityConditions(captures, probe);
  } catch {
    return rejectAllFontConditions(
      conditionIds,
      "font identity condition records are duplicated or invalid",
    );
  }
  if (
    indexed.captures.size !== conditionIds.length ||
    indexed.requests.size !== conditionIds.length ||
    indexed.responses.size !== conditionIds.length ||
    !sameConditionOrder(captures, conditionIds) ||
    !sameConditionOrder(probe.requestCaptures, conditionIds) ||
    !sameConditionOrder(probe.responseCaptures, conditionIds)
  )
    return rejectAllFontConditions(conditionIds, "font identity condition coverage is incomplete");

  for (const conditionId of conditionIds) {
    const capture = indexed.captures.get(conditionId);
    const requestCapture = indexed.requests.get(conditionId);
    const responseCapture = indexed.responses.get(conditionId);
    if (!capture || !requestCapture || !responseCapture) {
      rejected.push({ conditionId, reason: "font identity condition is missing" });
      continue;
    }
    const reason = validateFontIdentityCondition(
      conditionId,
      capture,
      requestCapture,
      responseCapture,
      probe,
      undefined,
      evidence,
    );
    if (reason !== null) rejected.push({ conditionId, reason });
  }
  return { established: rejected.length === 0, rejected };
}
