import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { ImageComparisonSession } from "./image-comparison-session";
import { sha256File } from "./reference-capture";
import { ChromeEvidenceValidation } from "./stage-score";
import {
  assertCatalogStage90ConditionPlan,
  createCatalogStage90ConditionPlan,
  requiredStageScoreTuples,
} from "./stage-score-suite";
import { viewportPng } from "./stage-score-suite_test_png";

test("Chrome executable validation binds the expected digest and physical generation", () => {
  const temporary = fs.mkdtempSync(path.resolve("tmp/chrome-executable-validation-"));
  try {
    const executable = path.join(temporary, "chrome");
    const otherExecutable = path.join(temporary, "other-chrome");
    fs.writeFileSync(executable, "browser");
    fs.writeFileSync(otherExecutable, "another");
    const digest = sha256File(executable);
    const validation = new ChromeEvidenceValidation();
    validation.verifyExecutable(executable, digest);
    validation.verifyExecutable(executable, digest);
    expect(() => validation.verifyExecutable(executable, "0".repeat(64))).toThrow(
      "byte SHA differs",
    );
    expect(() => validation.verifyExecutable(otherExecutable, digest)).toThrow("byte SHA differs");
    validation.verifyUnchanged();
    fs.renameSync(otherExecutable, executable);
    expect(() => validation.verifyExecutable(executable, digest)).toThrow("executable changed");
    expect(() => validation.verifyUnchanged()).toThrow("executable changed");
  } finally {
    fs.rmSync(temporary, { recursive: true, force: true });
  }
});

test("image comparison session rehashes rewritten files and isolates thresholds", () => {
  const temporary = fs.mkdtempSync(path.resolve("tmp/image-comparison-session-"));
  try {
    const reference = viewportPng(temporary, { width: 4, height: 4, scale: 1 });
    const candidate = path.join(temporary, "candidate.png");
    fs.copyFileSync(reference, candidate);
    const session = new ImageComparisonSession();
    const first = session.compare(reference, candidate, 90);
    first.dimensions.width = 0;
    expect(session.compare(reference, candidate, 90).dimensions.width).toBeGreaterThan(0);
    const threshold = session.compare(reference, candidate, 99);
    expect(threshold.minScore).toBe(99);
    const rewritten = Bun.spawnSync(["magick", "-size", "4x4", "xc:black", candidate]);
    if (rewritten.exitCode !== 0) throw new Error("failed to rewrite candidate PNG");
    expect(session.compare(reference, candidate, 90).passed).toBe(false);
  } finally {
    fs.rmSync(temporary, { recursive: true, force: true });
  }
});
test("exports the same exact catalog-authoritative 84 condition tuples", () => {
  const tuples = requiredStageScoreTuples();
  expect(tuples).toHaveLength(84);
  expect(new Set(tuples.map((tuple) => tuple.conditionId)).size).toBe(84);
  expect(tuples).toContainEqual({
    conditionId: "typography/ja-en-mixed/1280x900@1",
    caseId: "typography",
    state: "ja-en-mixed",
    operationKind: "load-and-observe-target",
    targetSelector: ".mixed",
    viewport: { width: 1280, height: 900, scale: 1 },
  });
  expect(tuples).toContainEqual({
    conditionId: "resources/expected-state/620x900@1",
    caseId: "resources",
    state: "expected-state",
    operationKind: "script-await-resource-font",
    viewport: { width: 620, height: 900, scale: 1 },
  });
});

test("pins the physical exact-84 plan to current fixture and catalog bytes", () => {
  const plan = createCatalogStage90ConditionPlan();
  expect(plan.conditions).toHaveLength(84);
  expect(() => assertCatalogStage90ConditionPlan(plan as unknown as JsonValue)).not.toThrow();
  expect(() =>
    assertCatalogStage90ConditionPlan({
      ...plan,
      conditions: plan.conditions.slice(1),
    } as unknown as JsonValue),
  ).toThrow(/coverage is incomplete/);
  expect(() =>
    assertCatalogStage90ConditionPlan({
      ...plan,
      conditions: plan.conditions.map((condition, index) =>
        index === 0 ? { ...condition, sourceSha256: "0".repeat(64) } : condition,
      ),
    } as unknown as JsonValue),
  ).toThrow(/source differs/);
});
