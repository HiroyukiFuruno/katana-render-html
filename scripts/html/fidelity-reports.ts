import fs from "node:fs";
import path from "node:path";
import {
  assertCatalogComplete,
  type FeatureCaseResult,
  type FeatureResultStatus,
  loadFeatureCatalog,
} from "./feature-catalog";
import type { FidelityPhase } from "./fidelity-phase";
import type { CaseResult, SuiteOptions, SuiteScope, SuiteViewport } from "./fidelity-model";
import { scopedOutputFilename } from "./fidelity-options";

export function writeSuiteOutputs(
  options: SuiteOptions,
  phase: FidelityPhase,
  threshold: number,
  scope: SuiteScope,
  viewports: readonly SuiteViewport[],
  binarySha256: string,
  tocBinarySha256: string | null,
  results: CaseResult[],
): void {
  writeCaptureBuild(options.output, scope, viewports, binarySha256, tocBinarySha256);
  const resultOutput = suiteResultOutput(phase, threshold, scope, viewports, results);
  fs.writeFileSync(
    path.join(
      options.output,
      scopedOutputFilename(scope, phase === "final" ? "scores.json" : `${phase}-scores.json`),
    ),
    `${JSON.stringify(resultOutput, null, 2)}\n`,
  );
}

function writeCaptureBuild(
  output: string,
  scope: SuiteScope,
  viewports: readonly SuiteViewport[],
  binarySha256: string,
  tocBinarySha256: string | null,
): void {
  const metadata = scope === "partial" ? { scope, viewports } : {};
  fs.writeFileSync(
    path.join(output, scopedOutputFilename(scope, "capture-build.json")),
    `${JSON.stringify({ binarySha256, tocBinarySha256, ...metadata }, null, 2)}\n`,
  );
}

function suiteResultOutput(
  phase: FidelityPhase,
  threshold: number,
  scope: SuiteScope,
  viewports: readonly SuiteViewport[],
  results: CaseResult[],
): unknown {
  if (scope === "partial") {
    const metadata = { scope, viewports };
    return phase === "final"
      ? { ...metadata, results }
      : { phase, threshold, ...metadata, results };
  }
  return phase === "final" ? results : { phase, threshold, results };
}

export function visualFeatureStatus(
  feature: string,
  capturePassed: boolean,
  writingModeVerified = false,
): FeatureResultStatus {
  if (!capturePassed) return "failed";
  return feature === "writing-mode" && !writingModeVerified ? "unverified" : "passed";
}

export function visualCaseStatus(
  featureStatuses: Record<string, FeatureResultStatus>,
): FeatureResultStatus {
  const statuses = Object.values(featureStatuses);
  if (statuses.includes("failed")) return "failed";
  return statuses.every((status) => status === "passed") ? "passed" : "unverified";
}

export function writeVisualCatalogResults(
  output: string,
  results: CaseResult[],
  phase: FidelityPhase,
  threshold: number,
  scope: SuiteScope,
  viewports: readonly SuiteViewport[],
  writingModeVerified: boolean,
): void {
  const catalog = loadFeatureCatalog();
  assertCatalogComplete(catalog);
  const visualResults: FeatureCaseResult[] = catalog.visualAspects.map((entry) => {
    const fixture = path.basename(entry.fixture, path.extname(entry.fixture));
    const captures = results.filter(
      (result) => result.fixture === fixture || result.fixture.startsWith(`${fixture}-toc-`),
    );
    if (captures.length === 0) throw new Error(`unrun visual feature case: ${entry.id}`);
    const passed = captures.every((result) => result.passed);
    const features = Object.fromEntries(
      entry.features.map((feature) => [
        feature,
        visualFeatureStatus(feature, passed, writingModeVerified),
      ]),
    );
    return {
      caseId: entry.id,
      status: visualCaseStatus(features),
      features,
    };
  });
  const outputResults =
    scope === "partial"
      ? {
          scope,
          viewports,
          ...(phase === "final" ? {} : { phase, threshold }),
          results: visualResults,
        }
      : phase === "final"
        ? visualResults
        : { phase, threshold, results: visualResults };
  fs.writeFileSync(
    path.join(
      output,
      scopedOutputFilename(
        scope,
        phase === "final" ? "visual-feature-results.json" : `${phase}-visual-feature-results.json`,
      ),
    ),
    `${JSON.stringify(outputResults, null, 2)}\n`,
  );
  if (visualResults.some((result) => result.status !== "passed"))
    throw new Error("visual feature catalog score gate failed");
}
