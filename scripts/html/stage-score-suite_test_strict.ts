import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import fs from "node:fs";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { assertStageScoreSuite } from "./stage-score-suite";
import { readJsonObject } from "./stage-score-suite_test_files";
import { objectConditions, suiteFixture } from "./stage-score-suite_test_fixtures";
import type { JsonObject } from "./stage-score-suite_test_types";

function withRewrittenReceipt(file: string, receipt: JsonObject, verify: () => void): void {
  const original = fs.readFileSync(file);
  try {
    fs.writeFileSync(file, JSON.stringify(receipt));
    verify();
  } finally {
    fs.writeFileSync(file, original);
  }
}

describe("strict suite rejects missing, unknown, swapped, reused and candidate-sourced raw receipts", () => {
  let fixture: ReturnType<typeof suiteFixture>;
  beforeAll(() => {
    fixture = suiteFixture();
  });
  afterAll(() => fixture.cleanup());

  test("missing KRR raw report", () => {
    const missingReceipt = structuredClone(fixture.value);
    delete (objectConditions(missingReceipt)[0] as JsonObject).rawKrrReportPath;
    expect(() => assertStageScoreSuite(missingReceipt, fixture.trustedPlan as JsonValue)).toThrow(
      /KRR raw report path/,
    );
  });

  test("candidate-sourced Chrome receipt", () => {
    const candidateSourced = structuredClone(fixture.value);
    (objectConditions(candidateSourced)[0] as JsonObject).chromeReceiptPath =
      "candidate-derived.json";
    expect(() => assertStageScoreSuite(candidateSourced, fixture.trustedPlan as JsonValue)).toThrow(
      /unknown candidate condition fields/,
    );
  });

  test("reused Chrome raw receipt SHA", () => {
    const reused = structuredClone(fixture.trustedPlan);
    (objectConditions(reused)[1] as JsonObject).chromeReceiptSha256 =
      (objectConditions(reused)[0] as JsonObject).chromeReceiptSha256 ?? "";
    expect(() => assertStageScoreSuite(fixture.value as JsonValue, reused)).toThrow(
      /reused Chrome raw receipt SHA/,
    );
  });

  test("unknown Chrome receipt", () => {
    const chromeUnknown = structuredClone(fixture.trustedPlan);
    const chromePath = objectConditions(chromeUnknown)[0]?.chromeReceiptPath as string;
    const chromeReceipt = readJsonObject(chromePath);
    chromeReceipt.status = "unknown";
    chromeReceipt.unknownReason = "font source not physically bound";
    withRewrittenReceipt(chromePath, chromeReceipt, () => {
      (objectConditions(chromeUnknown)[0] as JsonObject).chromeReceiptSha256 =
        sha256File(chromePath);
      expect(() => assertStageScoreSuite(fixture.value as JsonValue, chromeUnknown)).toThrow(
        /identity differs/,
      );
    });
  });

  test("swapped Chrome receipt identities", () => {
    const swappedChrome = structuredClone(fixture.trustedPlan);
    const firstChrome = objectConditions(swappedChrome)[0] as JsonObject;
    const secondChrome = objectConditions(swappedChrome)[1] as JsonObject;
    const firstChromePath = firstChrome.chromeReceiptPath as string;
    const secondChromePath = secondChrome.chromeReceiptPath as string;
    firstChrome.chromeReceiptPath = secondChromePath;
    firstChrome.chromeReceiptSha256 = sha256File(secondChromePath);
    secondChrome.chromeReceiptPath = firstChromePath;
    secondChrome.chromeReceiptSha256 = sha256File(firstChromePath);
    expect(() => assertStageScoreSuite(fixture.value as JsonValue, swappedChrome)).toThrow(
      /identity differs/,
    );
  });

  test("reused KRR execution nonce", () => {
    const reusedNonce = structuredClone(fixture.value);
    const nonceConditions = objectConditions(reusedNonce);
    const firstRawPath = nonceConditions[0]?.rawKrrReportPath as string;
    const secondRawPath = nonceConditions[1]?.rawKrrReportPath as string;
    const firstRaw = readJsonObject(firstRawPath);
    const secondRaw = readJsonObject(secondRawPath);
    secondRaw.executionNonce = firstRaw.executionNonce as string;
    withRewrittenReceipt(secondRawPath, secondRaw, () => {
      (nonceConditions[1] as JsonObject).rawKrrReportSha256 = sha256File(secondRawPath);
      expect(() => assertStageScoreSuite(reusedNonce, fixture.trustedPlan as JsonValue)).toThrow(
        /reused KRR execution nonce/,
      );
    });
  });

  test("swapped KRR report identities", () => {
    const swapped = structuredClone(fixture.value);
    const rawPath = (objectConditions(swapped)[0] as JsonObject).rawKrrReportPath as string;
    const otherPath = (objectConditions(swapped)[1] as JsonObject).rawKrrReportPath as string;
    (objectConditions(swapped)[0] as JsonObject).rawKrrReportPath = otherPath;
    (objectConditions(swapped)[0] as JsonObject).rawKrrReportSha256 = sha256File(otherPath);
    (objectConditions(swapped)[1] as JsonObject).rawKrrReportPath = rawPath;
    (objectConditions(swapped)[1] as JsonObject).rawKrrReportSha256 = sha256File(rawPath);
    expect(() => assertStageScoreSuite(swapped, fixture.trustedPlan as JsonValue)).toThrow(
      /identity mismatch/,
    );
  });

  test("unknown KRR operation", () => {
    const unknown = structuredClone(fixture.value);
    const unknownPath = (objectConditions(unknown)[0] as JsonObject).rawKrrReportPath as string;
    const report = readJsonObject(unknownPath);
    report.status = "unknown";
    report.unknownReason = "observer API unavailable";
    report.operationEvidence = {
      schema: "krr-html84-operation-evidence-v1",
      kind: report.operationKind as string,
      status: "unknown",
      reason: report.unknownReason as string,
    };
    withRewrittenReceipt(unknownPath, report, () => {
      (objectConditions(unknown)[0] as JsonObject).rawKrrReportSha256 = sha256File(unknownPath);
      expect(() => assertStageScoreSuite(unknown, fixture.trustedPlan as JsonValue)).toThrow(
        /unknown/,
      );
    });
  });
});
