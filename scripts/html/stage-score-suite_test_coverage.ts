import { expect, test } from "bun:test";
import type { JsonValue } from "./dynamic-state";
import { assertStageScoreSuite } from "./stage-score-suite";
import { suiteFixture } from "./stage-score-suite_test_fixtures";
import type { JsonObject } from "./stage-score-suite_test_types";

test("rejects missing, duplicate, unrecognized, and mismatched condition provenance", () => {
  const fixture = suiteFixture();
  try {
    const conditions = fixture.value.conditions as JsonValue[];
    const first = conditions[0] as JsonObject;
    expect(() =>
      assertStageScoreSuite(
        { ...fixture.value, conditions: conditions.slice(1) } as JsonValue,
        fixture.trustedPlan as JsonValue,
      ),
    ).toThrow("missing suite tuple");
    expect(() =>
      assertStageScoreSuite(
        {
          ...fixture.value,
          conditions: [first, { ...first, conditionId: "different-id" }, ...conditions.slice(1)],
        } as JsonValue,
        fixture.trustedPlan as JsonValue,
      ),
    ).toThrow("duplicate suite tuple");
    expect(() =>
      assertStageScoreSuite(
        {
          ...fixture.value,
          conditions: conditions.map((condition, index) =>
            index === 0 ? { ...(condition as JsonObject), state: "unrecognized-state" } : condition,
          ),
        } as JsonValue,
        fixture.trustedPlan as JsonValue,
      ),
    ).toThrow("unrecognized suite tuple");
    expect(() =>
      assertStageScoreSuite(
        {
          ...fixture.value,
          conditions: conditions.map((condition, index) =>
            index === 0
              ? { ...(condition as JsonObject), sourceSha256: "0".repeat(64) }
              : condition,
          ),
        } as JsonValue,
        fixture.trustedPlan as JsonValue,
      ),
    ).toThrow("condition source SHA differs");
    expect(() =>
      assertStageScoreSuite(
        {
          ...fixture.value,
          conditions: conditions.map((condition, index) =>
            index === 0
              ? { ...(condition as JsonObject), binarySha256: "1".repeat(64) }
              : condition,
          ),
        } as JsonValue,
        fixture.trustedPlan as JsonValue,
      ),
    ).toThrow("condition binary differs");
    expect(() =>
      assertStageScoreSuite(
        {
          ...fixture.value,
          conditions: conditions.map((condition, index) =>
            index === 0
              ? {
                  ...(condition as JsonObject),
                  trusted: (fixture.trustedPlan.conditions as JsonValue[])[0],
                }
              : condition,
          ),
        } as JsonValue,
        fixture.trustedPlan as JsonValue,
      ),
    ).toThrow("candidate suite must not include trusted data");
  } finally {
    fixture.cleanup();
  }
}, 30000);
