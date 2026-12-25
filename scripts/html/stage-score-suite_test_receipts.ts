import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import { validateCatalogChromeCaptures } from "./fidelity-acceptance-cli";
import { sha256File } from "./reference-capture";
import { validateCatalogRawStage90Captures } from "./stage-score-suite";
import { rawCaptureFixture } from "./stage-score-suite_test_capture-fixtures";
import {
  readJsonObject,
  requireJsonObject,
  writePinnedJson,
  writePinnedManifest,
} from "./stage-score-suite_test_files";
import { objectConditions, requiredString } from "./stage-score-suite_test_fixtures";
import {
  addFontIdentityEvidence,
  introducePhysicalFontMismatch,
} from "./stage-score-suite_test_font-fixtures";
import type { JsonObject } from "./stage-score-suite_test_types";

describe("physical catalog capture v2 receipts", () => {
  let fixture: ReturnType<typeof rawCaptureFixture>;
  beforeAll(() => {
    fixture = rawCaptureFixture();
  });
  afterAll(() => fixture?.cleanup());

  test("validates 84 real receipt pairs and scores every independent raw image", () => {
    const results = validateCatalogRawStage90Captures(
      fixture.manifest,
      fixture.plan,
      fixture.planPath,
    );
    expect(results).toHaveLength(84);
    expect(results.every((result) => result.score === 100)).toBe(true);
  });

  test.each([
    "missing schema",
    "wrong schema",
    "missing proof",
    "changed proof",
    "missing current build",
  ] as const)("rejects catalog capture v2 with %s", (change) => {
    const manifest = { ...fixture.manifest };
    if (change === "missing schema") delete manifest.schema;
    if (change === "wrong schema") manifest.schema = "krr-html84-catalog-captures-v1";
    if (change === "missing proof") delete manifest.binaryProof;
    if (change === "missing current build") delete manifest.currentBuild;
    if (change === "changed proof") {
      const proof = manifest.binaryProof as JsonObject;
      manifest.binaryProof = { ...proof, sha256: "0".repeat(64) };
    }
    expect(() =>
      validateCatalogRawStage90Captures(manifest, fixture.plan, fixture.planPath),
    ).toThrow();
  });
});

test.each([
  ["matching physical font", false],
  ["physical font mismatch", true],
] as const)("CLI validates %s evidence", (_label, mismatch) => {
  const fixture = rawCaptureFixture();
  try {
    const paths = addFontIdentityEvidence(fixture);
    if (mismatch) introducePhysicalFontMismatch(fixture, paths);
    const result = requireJsonObject(
      validateCatalogChromeCaptures(paths.manifestPath, fixture.planPath),
      "CLI result",
    );
    expect(result.acceptance).toBe(!mismatch);
    expect(result.fontIdentityEquivalence).toBe(mismatch ? "not-established" : "established");
    if (mismatch) expect(result.fontIdentityDiagnostics).not.toEqual([]);
    else expect(result.fontIdentityDiagnostics).toEqual([]);
  } finally {
    fixture.cleanup();
  }
});

test.each(["missing", "loading", "mismatch"] as const)(
  "rejects Chrome font readiness evidence: %s",
  (mode) => {
    const fixture = rawCaptureFixture();
    try {
      const paths = addFontIdentityEvidence(fixture);
      const first = objectConditions(fixture.manifest)[0];
      if (!first) throw new Error("missing readiness fixture condition");
      if (mode === "missing") delete first.fontReadiness;
      if (mode === "loading") {
        const receipt = readJsonObject(
          requiredString(first.chromeReceiptPath, "Chrome receipt path"),
        );
        receipt.fontReadiness = { status: "loading" };
        const receiptPath = requiredString(first.chromeReceiptPath, "Chrome receipt path");
        writePinnedJson(receipt, receiptPath);
        first.chromeReceiptSha256 = sha256File(receiptPath);
        first.fontReadiness = { status: "loading" };
      }
      if (mode === "mismatch") first.fontReadiness = { status: "loading" };
      writePinnedManifest(fixture, paths.manifestPath);
      if (mode === "loading") {
        expect(() => validateCatalogChromeCaptures(paths.manifestPath, fixture.planPath)).toThrow(
          /Chrome fonts are not ready/,
        );
        return;
      }
      const result = requireJsonObject(
        validateCatalogChromeCaptures(paths.manifestPath, fixture.planPath),
        "CLI result",
      );
      expect(result.acceptance).toBe(false);
      expect(result.fontIdentityEquivalence).toBe("not-established");
    } finally {
      fixture.cleanup();
    }
  },
);

test("raw stage90 adapter rejects a capture that is not strictly observed", () => {
  const fixture = rawCaptureFixture();
  try {
    const first = objectConditions(fixture.manifest)[0];
    if (!first) throw new Error("missing raw fixture row");
    first.status = "unverified";
    expect(() =>
      validateCatalogRawStage90Captures(fixture.manifest, fixture.plan, fixture.planPath),
    ).toThrow(/not verified/);
  } finally {
    fixture.cleanup();
  }
});
