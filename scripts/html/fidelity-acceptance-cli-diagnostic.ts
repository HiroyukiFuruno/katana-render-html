import fs from "node:fs";
import type { FontInstanceSetDifference } from "./catalog-font-equivalence";
import { catalogStage90RejectionDiagnostics } from "./catalog-stage90-rejection-diagnostics";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import {
  indexFontIdentityConditions,
  validateFontIdentityCondition,
} from "./fidelity-acceptance-cli-conditions";
import { jsonRecord } from "./fidelity-acceptance-cli-files";
import { validateCatalogFontProbe } from "./fidelity-acceptance-cli-probe";
import {
  assertCatalogStage90ConditionPlan,
  createCatalogStage90ConditionPlan,
} from "./stage-score-suite";

export function reportCatalogDiagnosticFontChecks(
  finalized: JsonValue,
  testedConditionIds: string[],
): void {
  const manifest = jsonRecord(finalized, "diagnostic capture manifest");
  const captures = jsonRecords(manifest.conditions, "diagnostic capture conditions");
  const probe = validateCatalogFontProbe(manifest);
  const indexed = indexFontIdentityConditions(captures, probe);
  const instanceDifferences: { conditionId: string; difference: FontInstanceSetDifference }[] = [];
  const validated = testedConditionIds.map((conditionId) => {
    const capture = indexed.captures.get(conditionId);
    const request = indexed.requests.get(conditionId);
    const response = indexed.responses.get(conditionId);
    if (!capture || !request || !response)
      throw new Error("Diagnostic font evidence is incomplete");
    if (capture.status !== "captured") return capture;
    const reason = validateFontIdentityCondition(
      conditionId,
      capture,
      request,
      response,
      probe,
      (difference) => instanceDifferences.push({ conditionId, difference }),
    );
    return reason === null
      ? capture
      : {
          ...capture,
          status: "unverified",
          fontIdentityFailureStage: "font-reconciliation-provenance",
          fontIdentityUnknownReasons: [reason],
        };
  });
  const rejections = catalogStage90RejectionDiagnostics(testedConditionIds, validated);
  console.info(
    JSON.stringify({
      ...rejections,
      profile: "selected-conditions",
      acceptance: false,
      testedConditionIds,
      ...(instanceDifferences.length > 0 ? { instanceDifferences } : {}),
    }),
  );
}

export function writeCatalogStage90Plan(output: string): void {
  const serialized = JSON.stringify(createCatalogStage90ConditionPlan(), null, 2);
  assertCatalogStage90ConditionPlan(JSON.parse(serialized) as JsonValue);
  fs.writeFileSync(output, `${serialized}\n`, { flag: "wx" });
  const written = JSON.parse(fs.readFileSync(output, "utf8")) as JsonValue;
  assertCatalogStage90ConditionPlan(written);
}
