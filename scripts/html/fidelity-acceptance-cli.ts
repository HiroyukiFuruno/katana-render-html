import fs from "node:fs";
import path from "node:path";
import {
  currentCatalogBuild,
  freezeCatalogBinary,
  resumeCatalogBinary,
  validateCatalogBinaryClosure,
} from "./catalog-capture-binary";
import { reportCatalogSystemFonts } from "./catalog-chrome-system-font-diagnostic";
import { runDynamicFidelity } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import { assertFeatureResultReportsComplete, loadFeatureCatalog } from "./feature-catalog";
import { validateCatalogChromeCaptures } from "./fidelity-acceptance-cli-captures";
import {
  reportCatalogDiagnosticFontChecks,
  writeCatalogStage90Plan,
} from "./fidelity-acceptance-cli-diagnostic";
import { fidelityAcceptancePlan } from "./fidelity-acceptance-cli-options";
import type {
  CatalogCapturePlan,
  CatalogDiagnosticCapturePlan,
  FidelityAcceptancePlan,
} from "./fidelity-acceptance-cli-types";
import {
  assertInterimFeatureResultReportsComplete,
  assertRelease95FeatureResultReportsComplete,
} from "./interim-feature-results";
import { assertStageScoreSuite } from "./stage-score-suite";
import { tocBinaryFromBuildReport } from "./toc-fidelity";
import {
  captureChromeCatalogCondition,
  runCatalogStage90Captures,
  runCatalogStage90DiagnosticCaptures,
  runInputStateFidelity,
} from "./visual-state-fidelity";

export { validateCatalogChromeCaptures } from "./fidelity-acceptance-cli-captures";
export { fidelityAcceptancePlan } from "./fidelity-acceptance-cli-options";
export type { FidelityAcceptancePlan } from "./fidelity-acceptance-cli-types";
export { jsonResourceFiles } from "./visual-state-fidelity";

function validateReports(plan: Extract<FidelityAcceptancePlan, { kind: "reports" }>): void {
  const catalog = loadFeatureCatalog();
  if (plan.phase === "final")
    assertFeatureResultReportsComplete(catalog, plan.visualReport, plan.scriptReport);
  else if (plan.phase === "interim")
    assertInterimFeatureResultReportsComplete(catalog, plan.visualReport, plan.scriptReport);
  else assertRelease95FeatureResultReportsComplete(catalog, plan.visualReport, plan.scriptReport);
}

export async function runFidelityAcceptance(argv: readonly string[]): Promise<void> {
  const plan = fidelityAcceptancePlan(argv);
  if (plan.kind === "reports") {
    validateReports(plan);
    return;
  }
  if (plan.kind === "catalog-stage90-validate") {
    const candidate = JSON.parse(fs.readFileSync(plan.candidateSuite, "utf8")) as JsonValue;
    const trusted = JSON.parse(fs.readFileSync(plan.trustedPlan, "utf8")) as JsonValue;
    assertStageScoreSuite(candidate, trusted);
    return;
  }
  if (plan.kind === "catalog-stage90-validate-binary-closure") {
    process.stdout.write(`${JSON.stringify(validateCatalogBinaryClosure(plan.request))}\n`);
    return;
  }
  if (plan.kind === "catalog-stage90-validate-captures") {
    const envelope = validateCatalogChromeCaptures(plan.captureManifest, plan.conditionPlan);
    process.stdout.write(`${JSON.stringify(envelope)}\n`);
    return;
  }
  if (plan.kind === "catalog-stage90-plan") {
    writeCatalogStage90Plan(plan.output);
    return;
  }
  if (plan.kind === "catalog-stage90-capture") {
    await runCatalogCapture(plan);
    return;
  }
  if (plan.kind === "catalog-stage90-diagnostic-capture") {
    await runCatalogDiagnosticCapture(plan);
    return;
  }
  if (plan.kind === "catalog-stage90-system-fonts") {
    await reportCatalogSystemFonts(plan.observer, async (browser, entry, tuple, screenshot) => {
      const capture = await captureChromeCatalogCondition(
        browser,
        entry,
        tuple.state,
        screenshot,
        tuple.viewport,
        tuple.conditionId,
        tuple.sourceSha256,
      );
      return capture.fontIdentityObservation.selectedFonts;
    });
    return;
  }
  const binary = tocBinaryFromBuildReport(plan.buildReport);
  const capture = plan.kind === "input-state" ? runInputStateFidelity : runDynamicFidelity;
  if (plan.options) await capture(binary, plan.output, plan.threshold, plan.options);
  else await capture(binary, plan.output, plan.threshold);
}

async function runCatalogCapture(plan: CatalogCapturePlan): Promise<void> {
  const prior =
    plan.resume &&
    resumeCatalogBinary(
      plan.buildReport,
      plan.resume.observationManifestPath,
      plan.resume.finalizedManifestPath,
    );
  const binaryProof = prior
    ? prior.proof
    : freezeCatalogBinary(plan.buildReport, path.resolve(plan.output));
  const binary = prior ? prior.binary : path.join(path.dirname(binaryProof.path), "runtime-tests");
  const currentBuild = prior ? prior.currentBuild : currentCatalogBuild(plan.buildReport);
  await runCatalogStage90Captures(
    binary,
    plan.conditionPlan,
    plan.output,
    plan.resume,
    plan.chromeExecutable,
    binaryProof,
    currentBuild,
  );
}

async function runCatalogDiagnosticCapture(plan: CatalogDiagnosticCapturePlan): Promise<void> {
  const binaryProof = freezeCatalogBinary(plan.buildReport, path.resolve(plan.output));
  const binary = path.join(path.dirname(binaryProof.path), "runtime-tests");
  const currentBuild = currentCatalogBuild(plan.buildReport);
  const finalized = await runCatalogStage90DiagnosticCaptures(
    binary,
    plan.conditionPlan,
    plan.output,
    plan.diagnosticConditions,
    plan.chromeExecutable,
    binaryProof,
    currentBuild,
  );
  reportCatalogDiagnosticFontChecks(finalized, plan.diagnosticConditions);
}

if (import.meta.main) await runFidelityAcceptance(process.argv.slice(2));
