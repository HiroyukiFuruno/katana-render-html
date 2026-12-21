import fs from "node:fs";
import path from "node:path";
import { type CaseResult, scrollLabel, type SuiteOptions, type VIEWPORTS } from "./fidelity-model";
import {
  assertExpectedInputSha, type CaptureBrowser, type CaptureOptions, runWithCaptureBrowser,
} from "./reference-capture";
import { assertScrollCoverage } from "./scroll-coverage";

export function scrollPositionsMatch(expected: number, actual: number): boolean {
  return Math.abs(actual - expected) < 0.01;
}

export async function runCase(
  options: SuiteOptions,
  input: string,
  viewport: (typeof VIEWPORTS)[number],
  scroll: number,
  krrScrollY: number,
  expectedHtmlSha256: string,
  captureBrowser: CaptureBrowser,
): Promise<CaseResult> {
  const fixture = path.basename(input, path.extname(input));
  const outputDir = path.join(
    options.output,
    `${fixture}-${viewport.width}x${viewport.height}-scroll-${scrollLabel(scroll)}`,
  );
  const krrPath = path.join(
    options.output,
    "krr",
    fixture,
    `${viewport.width}x${viewport.height}-scale-1-scroll-${scroll}.png`,
  );
  const captureOptions: CaptureOptions = {
    htmlPath: input,
    krrPath,
    outputDir,
    width: viewport.width,
    height: viewport.height,
    scale: 1,
    mode: "scroll",
    scrollY: scroll,
    minScore: options.minScore,
    expectedHtmlSha256,
  };
  const score = await runWithCaptureBrowser(captureOptions, captureBrowser);
  const metadata = JSON.parse(fs.readFileSync(path.join(outputDir, "scores.json"), "utf8")) as {
    browser: { actualScrollY: number };
    input: { htmlSha256: string };
  };
  assertExpectedInputSha(expectedHtmlSha256, metadata.input.htmlSha256);
  const scrollMatches = scrollPositionsMatch(krrScrollY, metadata.browser.actualScrollY);
  const result: CaseResult = {
    fixture,
    width: viewport.width,
    height: viewport.height,
    requestedScrollY: scroll,
    krrScrollY,
    chromeScrollY: metadata.browser.actualScrollY,
    score,
    passed: score.passed && scrollMatches,
    outputDir,
  };
  const errors: string[] = [];
  if (!score.passed)
    errors.push(`score ${score.score.toFixed(2)} below ${score.minScore.toFixed(2)}`);
  if (!scrollMatches) {
    errors.push(`scroll mismatch: KRR ${krrScrollY}, Chrome ${metadata.browser.actualScrollY}`);
  }
  if (errors.length > 0) result.error = errors.join("; ");
  return result;
}

function retainScrollCoverageFailure(
  results: { passed: boolean; error?: string }[],
  error: unknown,
): void {
  const first = results[0];
  const message = error instanceof Error ? error.message : String(error);
  if (!first) throw new Error(message);
  first.passed = false;
  first.error = first.error ? `${first.error}; ${message}` : message;
}

export function validateViewportScrollCoverage(
  results: {
    chromeScrollY: number;
    krrScrollY: number;
    passed: boolean;
    error?: string;
  }[],
  maxScrollY: number,
  viewportHeight: number,
): void {
  try {
    assertScrollCoverage(
      results.map((result) => result.chromeScrollY),
      maxScrollY,
      viewportHeight,
    );
    assertScrollCoverage(
      results.map((result) => result.krrScrollY),
      maxScrollY,
      viewportHeight,
    );
  } catch (error) {
    retainScrollCoverageFailure(results, error);
  }
}

export function failedCase(
  options: SuiteOptions,
  fixture: string,
  viewport: (typeof VIEWPORTS)[number],
  scroll: number,
  krrScrollY: number,
  error: string,
): CaseResult {
  return {
    fixture,
    width: viewport.width,
    height: viewport.height,
    requestedScrollY: scroll,
    krrScrollY,
    chromeScrollY: -1,
    score: {
      score: 0,
      rmseScore: 0,
      maeScore: 0,
      minScore: options.minScore,
      passed: false,
      dimensions: { width: 0, height: 0 },
    },
    passed: false,
    outputDir: path.join(
      options.output,
      `${fixture}-${viewport.width}x${viewport.height}-scroll-${scrollLabel(scroll)}`,
    ),
    error,
  };
}
