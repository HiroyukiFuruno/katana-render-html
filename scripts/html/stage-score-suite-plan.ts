import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { assertCatalogComplete, loadFeatureCatalog } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import { requiredStageScoreTuples } from "./stage-score-suite-catalog";
import type { CatalogStage90ConditionPlan } from "./stage-score-suite-types";
import { record, records, sameViewport, text } from "./stage-score-suite-values";

export function createCatalogStage90ConditionPlan(
  catalogPath = "tests/fixtures/html/feature-catalog.json",
): CatalogStage90ConditionPlan {
  const catalog = loadFeatureCatalog(catalogPath);
  assertCatalogComplete(catalog);
  return {
    profile: "krr-html84-condition-plan-v1",
    acceptance: false,
    catalogPath: path.resolve(catalogPath),
    catalogSha256: sha256File(path.resolve(catalogPath)),
    conditions: requiredStageScoreTuples(catalog).map((tuple) => {
      const entry = [...catalog.visualAspects, ...catalog.scriptCases].find(
        (candidate) => candidate.id === tuple.caseId,
      );
      if (!entry) throw new Error(`missing catalog case for ${tuple.conditionId}`);
      const fixturePath = path.resolve("tests/fixtures/html", entry.fixture);
      return { ...tuple, fixturePath, sourceSha256: sha256File(fixturePath) };
    }),
  };
}

export function assertCatalogStage90ConditionPlan(
  value: JsonValue,
  catalogPath = "tests/fixtures/html/feature-catalog.json",
): CatalogStage90ConditionPlan {
  const plan = record(value, "catalog stage90 condition plan");
  if (plan.profile !== "krr-html84-condition-plan-v1" || plan.acceptance !== false)
    throw new Error("invalid catalog stage90 condition plan profile");
  const expected = createCatalogStage90ConditionPlan(catalogPath);
  if (
    path.resolve(text(plan.catalogPath, "catalog plan path")) !== expected.catalogPath ||
    plan.catalogSha256 !== expected.catalogSha256
  )
    throw new Error("catalog stage90 plan source differs");
  const supplied = records(plan.conditions, "catalog plan conditions");
  if (supplied.length !== expected.conditions.length)
    throw new Error("catalog stage90 plan condition coverage is incomplete");
  const byId = new Map(
    supplied.map((condition) => [text(condition.conditionId, "plan condition id"), condition]),
  );
  if (byId.size !== supplied.length)
    throw new Error("catalog stage90 plan has duplicate conditions");
  for (const condition of expected.conditions) {
    const actual = byId.get(condition.conditionId);
    if (!actual) throw new Error(`catalog stage90 plan is missing: ${condition.conditionId}`);
    if (
      actual.caseId !== condition.caseId ||
      actual.state !== condition.state ||
      actual.operationKind !== condition.operationKind ||
      actual.targetSelector !== condition.targetSelector ||
      !sameViewport(actual.viewport, condition.viewport) ||
      path.resolve(text(actual.fixturePath, "fixture path")) !== condition.fixturePath ||
      actual.sourceSha256 !== condition.sourceSha256
    )
      throw new Error(`catalog stage90 plan tuple or source differs: ${condition.conditionId}`);
  }
  return expected;
}
