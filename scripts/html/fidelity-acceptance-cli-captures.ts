import fs from "node:fs";
import { catalogFontAcceptance } from "./catalog-font-equivalence";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import {
  jsonText,
  readCatalogChromeInputs,
  validatedCatalogScoreCondition,
} from "./fidelity-acceptance-cli-files";
import {
  validateCatalogFontEquivalence,
  validateCatalogFontProbe,
} from "./fidelity-acceptance-cli-probe";
import { ChromeEvidenceValidation } from "./stage-score";
import { validateCatalogRawStage90Captures } from "./stage-score-suite";

export function validateCatalogChromeCaptures(
  captureManifestPath: string,
  conditionPlanPath: string,
): JsonValue {
  const { manifest, manifestPath, manifestSha256, plan, planPath, planSha256 } =
    readCatalogChromeInputs(captureManifestPath, conditionPlanPath);
  const captures = jsonRecords(manifest.conditions, "capture conditions");
  const evidence = new ChromeEvidenceValidation();
  const scores = validateCatalogRawStage90Captures(
    manifest,
    JSON.parse(fs.readFileSync(planPath, "utf8")) as JsonValue,
    planPath,
    undefined,
    evidence,
  );
  const fontProbe = validateCatalogFontProbe(manifest);
  const capturesById = new Map(
    captures.map((capture) => [jsonText(capture.conditionId, "condition id"), capture]),
  );
  const validated = scores.map((score) => {
    const capture = capturesById.get(score.conditionId);
    if (!capture) throw new Error(`catalog capture is missing: ${score.conditionId}`);
    return validatedCatalogScoreCondition(capture, score);
  });
  const fontEquivalence = validateCatalogFontEquivalence(
    plan.conditions.map((condition) => condition.conditionId),
    captures,
    fontProbe,
    evidence,
  );
  evidence.verifyUnchanged();
  const acceptance = catalogFontAcceptance(
    scores.map((score) => score.score),
    plan.conditions.length,
    fontEquivalence.established,
    fontEquivalence.rejected,
  );
  return {
    schema: "krr-html84-independent-stage90-validation-v1",
    acceptance: acceptance.acceptance,
    threshold: 90,
    measurement: "not-performed",
    fontIdentityEquivalence: acceptance.fontIdentityEquivalence,
    fontIdentityDiagnostics: fontEquivalence.rejected,
    fontIdentityProbe: fontProbe.report,
    manifestPath,
    manifestSha256,
    planPath,
    planSha256,
    conditions: validated,
  } as unknown as JsonValue;
}
