import { expect, test } from "bun:test";
import fs from "node:fs";
import { inspectCatalogRawStage90Reuse } from "./stage-score-suite";
import { rawCaptureFixture, reuseContext } from "./stage-score-suite_test_capture-fixtures";
import { objectConditions, requiredString } from "./stage-score-suite_test_fixtures";
import type { JsonObject } from "./stage-score-suite_test_types";

test("raw stage90 reuse inspection rejects a changed single receipt", () => {
  const fixture = rawCaptureFixture();
  try {
    const first = objectConditions(fixture.manifest)[0];
    if (!first) throw new Error("missing raw fixture row");
    const receiptPath = requiredString(first.chromeReceiptPath, "Chrome receipt path");
    fs.appendFileSync(receiptPath, "changed");
    const result = inspectCatalogRawStage90Reuse(
      fixture.manifest,
      fixture.plan,
      reuseContext(fixture),
    );
    expect(result.reusableConditionIds).toHaveLength(83);
    expect(result.rejected).toHaveLength(1);
    expect(result.rejected[0]?.conditionId).toBe(requiredString(first.conditionId, "condition ID"));
  } finally {
    fixture.cleanup();
  }
});

test("raw stage90 reuse inspection rejects a changed current Chrome identity", () => {
  const fixture = rawCaptureFixture();
  try {
    const result = inspectCatalogRawStage90Reuse(fixture.manifest, fixture.plan, {
      ...reuseContext(fixture),
      chromeExecutableSha256: "0".repeat(64),
    });
    expect(result.reusableConditionIds).toHaveLength(0);
    expect(result.rejected).toHaveLength(84);
    expect(
      result.rejected.every(
        ({ reason }) => reason === "current Chrome executable identity differs",
      ),
    ).toBe(true);
  } finally {
    fixture.cleanup();
  }
});

test("raw stage90 reuse inspection rejects a changed Chrome runtime version", () => {
  const fixture = rawCaptureFixture();
  try {
    const result = inspectCatalogRawStage90Reuse(fixture.manifest, fixture.plan, {
      ...reuseContext(fixture),
      chromeRuntimeVersion: "chrome-test-runtime/2",
    });
    expect(result.reusableConditionIds).toHaveLength(0);
    expect(result.rejected).toHaveLength(84);
    expect(
      result.rejected.every(({ reason }) => reason === "current Chrome runtime version differs"),
    ).toBe(true);
  } finally {
    fixture.cleanup();
  }
});

test.each([
  ["font inventory", { inventorySha256: "3".repeat(64) }],
  ["Python executable", { pythonExecutableSha256: "4".repeat(64) }],
])("raw stage90 reuse inspection rejects changed %s identity", (_label, change) => {
  const fixture = rawCaptureFixture();
  try {
    const context = reuseContext(fixture);
    const fontEnvironment = context.producerContext.fontEnvironment;
    if (!fontEnvironment) throw new Error("missing font environment fixture");
    const result = inspectCatalogRawStage90Reuse(fixture.manifest, fixture.plan, {
      ...context,
      producerContext: {
        ...context.producerContext,
        fontEnvironment: {
          ...fontEnvironment,
          ...change,
        },
      },
    });
    expect(result.reusableConditionIds).toHaveLength(0);
    expect(result.rejected).toHaveLength(84);
  } finally {
    fixture.cleanup();
  }
});

test.each(["captured", "current"] as const)(
  "raw stage90 reuse inspection rejects unavailable %s font environment",
  (side) => {
    const fixture = rawCaptureFixture();
    try {
      const context = reuseContext(fixture);
      if (side === "captured") {
        const producerContext = fixture.manifest.producerContext as JsonObject;
        const fontEnvironment = producerContext.fontEnvironment as unknown as JsonObject;
        fontEnvironment.cacheable = false;
      } else {
        const fontEnvironment = context.producerContext.fontEnvironment as unknown as JsonObject;
        fontEnvironment.cacheable = false;
      }
      const result = inspectCatalogRawStage90Reuse(fixture.manifest, fixture.plan, context);
      expect(result.reusableConditionIds).toHaveLength(0);
      expect(result.rejected).toHaveLength(84);
      expect(result.rejected.every(({ reason }) => reason.includes("font environment"))).toBe(true);
    } finally {
      fixture.cleanup();
    }
  },
);

test("raw stage90 reuse inspection rejects duplicate condition inventory", () => {
  const fixture = rawCaptureFixture();
  try {
    const captures = fixture.manifest.conditions;
    if (!Array.isArray(captures)) throw new Error("missing raw captures");
    const first = captures[0];
    if (!first) throw new Error("missing raw fixture row");
    captures.push(first);
    const result = inspectCatalogRawStage90Reuse(
      fixture.manifest,
      fixture.plan,
      reuseContext(fixture),
    );
    expect(result.reusableConditionIds).toHaveLength(0);
    expect(result.rejected).toHaveLength(84);
    expect(result.rejected.every(({ reason }) => reason.includes("incomplete or duplicated"))).toBe(
      true,
    );
  } finally {
    fixture.cleanup();
  }
});
