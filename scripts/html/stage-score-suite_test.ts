import "./stage-score-suite_test_basics";
import "./stage-score-suite_test_receipts";
import "./stage-score-suite_test_identity";
import "./stage-score-suite_test_reuse";
import "./stage-score-suite_test_strict";
import "./stage-score-suite_test_coverage";
import { expect, test } from "bun:test";
import type { JsonValue } from "./dynamic-state";
import { assertStageScoreSuite } from "./stage-score-suite";
import { suiteFixture } from "./stage-score-suite_test_fixtures";

test("accepts every catalog state and viewport as an independent stage condition", () => {
  const fixture = suiteFixture();
  try {
    expect(() =>
      assertStageScoreSuite(fixture.value as JsonValue, fixture.trustedPlan as JsonValue),
    ).not.toThrow();
  } finally {
    fixture.cleanup();
  }
}, 30000);
