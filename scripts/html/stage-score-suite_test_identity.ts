import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import {
  assertCatalogCaptureIdentity,
  inspectCatalogRawStage90Reuse,
  validateCatalogRawStage90Captures,
} from "./stage-score-suite";
import { rawCaptureFixture, reuseContext } from "./stage-score-suite_test_capture-fixtures";
import { captureForCondition } from "./stage-score-suite_test_files";
import { objectConditions, requiredString } from "./stage-score-suite_test_fixtures";
import type { JsonObject } from "./stage-score-suite_test_types";

test("raw stage90 reuse inspection accepts only current binary and Chrome receipts", () => {
  const fixture = rawCaptureFixture();
  try {
    const context = reuseContext(fixture);
    const result = inspectCatalogRawStage90Reuse(fixture.manifest, fixture.plan, context);
    expect(result.reusableConditionIds).toHaveLength(84);
    expect(result.rejected).toHaveLength(0);
  } finally {
    fixture.cleanup();
  }
});

const identityMutations: ReadonlyArray<readonly [string, (capture: JsonObject) => void]> = [
  ["missing selector", (capture: JsonObject) => delete capture.targetSelector],
  ["different selector", (capture: JsonObject) => (capture.targetSelector = ".other")],
  ["different viewport", (capture: JsonObject) => (capture.viewport = { width: 1 })],
  ["different source", (capture: JsonObject) => (capture.sourceSha256 = "0".repeat(64))],
  ["different binary", (capture: JsonObject) => (capture.binarySha256 = "0".repeat(64))],
];

function identityFixture(): {
  fixture: ReturnType<typeof rawCaptureFixture>;
  condition: Parameters<typeof assertCatalogCaptureIdentity>[0];
  capture: JsonObject;
} {
  const fixture = rawCaptureFixture();
  const conditionValue = objectConditions(fixture.plan).find(
    (value: JsonObject) => value.targetSelector !== undefined,
  );
  const condition = conditionValue as unknown as Parameters<typeof assertCatalogCaptureIdentity>[0];
  if (!condition || !conditionValue) {
    fixture.cleanup();
    throw new Error("missing raw fixture row");
  }
  return { fixture, condition, capture: captureForCondition(fixture, conditionValue) };
}

test.each(identityMutations)("raw stage90 identity rejects %s", (_label, mutate) => {
  const { fixture, condition, capture } = identityFixture();
  try {
    const binarySha = requiredString(fixture.manifest.binarySha256, "fixture binary SHA");
    expect(() => assertCatalogCaptureIdentity(condition, capture, binarySha)).not.toThrow();
    mutate(capture);
    expect(() => assertCatalogCaptureIdentity(condition, capture, binarySha)).toThrow(
      /catalog raw capture identity differs/,
    );
  } finally {
    fixture.cleanup();
  }
});

test("raw stage90 identity validation leaves late metadata checks to the strict reader", () => {
  const { fixture, condition, capture } = identityFixture();
  try {
    const binarySha256 = requiredString(capture.binarySha256, "binary SHA");
    capture.status = "unverified";
    expect(() => assertCatalogCaptureIdentity(condition, capture, binarySha256)).not.toThrow();
    expect(() =>
      validateCatalogRawStage90Captures(fixture.manifest, fixture.plan, fixture.planPath),
    ).toThrow(/not verified/);
  } finally {
    fixture.cleanup();
  }
});

test("raw stage90 reuse inspection rejects an invalid current plan before cache review", () => {
  const fixture = rawCaptureFixture();
  try {
    const invalidPlan = { ...fixture.plan, conditions: [] };
    expect(() =>
      inspectCatalogRawStage90Reuse(fixture.manifest, invalidPlan, reuseContext(fixture)),
    ).toThrow(/condition coverage is incomplete/);
  } finally {
    fixture.cleanup();
  }
});

test("raw stage90 reuse inspection accepts a copied current plan", () => {
  const fixture = rawCaptureFixture();
  try {
    const copiedPlanPath = path.join(path.dirname(fixture.planPath), "copied-plan.json");
    fs.writeFileSync(copiedPlanPath, fs.readFileSync(fixture.planPath));
    const result = inspectCatalogRawStage90Reuse(fixture.manifest, fixture.plan, {
      ...reuseContext(fixture),
      planPath: copiedPlanPath,
    });
    expect(result.reusableConditionIds).toHaveLength(84);
    expect(result.rejected).toHaveLength(0);
  } finally {
    fixture.cleanup();
  }
});
