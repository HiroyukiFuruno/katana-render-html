import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { type CaptureBrowser, createCaptureBrowser } from "./reference-browser";
import { type CaptureOptions, parseOptions } from "./reference-capture-options";
import { compareImages, type ScoreReport, writeDiff } from "./reference-image-metrics";

export {
  assertNoFailedAssets, collectFailedAssetResponses, failedAssetUrls, type ImageFailurePolicy, waitForAssets,
} from "./reference-assets";
export { type CaptureBrowser, createCaptureBrowser } from "./reference-browser";
export { type CaptureMode, type CaptureOptions, parseOptions } from "./reference-capture-options";
export {
  compareImages, type ImageSize, parseMetricOutput, type ScoreReport, scoreFromErrors,
} from "./reference-image-metrics";

export function sha256File(filePath: string): string {
  return createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

export function assertInputUnchanged(before: string, after: string): void {
  if (before !== after) throw new Error("HTML input changed while capture was running");
}

export function assertExpectedInputSha(expected: string | undefined, actual: string): void {
  if (expected !== undefined && expected !== actual) {
    throw new Error(`HTML input SHA changed: expected ${expected}, got ${actual}`);
  }
}

export function assertExactlyOneReportedInputSha(output: string, expected: string): string {
  const matches = [...output.matchAll(/source_sha256=([0-9a-f]{64})\b/gi)];
  const actual = matches[0]?.[1]?.toLowerCase();
  if (matches.length !== 1 || actual === undefined) {
    throw new Error("KRR probe did not report exactly one source SHA");
  }
  assertExpectedInputSha(expected, actual);
  return actual;
}

function validateCaptureInputs(options: CaptureOptions): string {
  if (!fs.existsSync(options.htmlPath))
    throw new Error(`HTML input does not exist: ${options.htmlPath}`);
  if (!fs.existsSync(options.krrPath))
    throw new Error(`KRR PNG does not exist: ${options.krrPath}`);
  const htmlSha256Before = sha256File(options.htmlPath);
  assertExpectedInputSha(options.expectedHtmlSha256, htmlSha256Before);
  return htmlSha256Before;
}

export async function run(options: CaptureOptions): Promise<ScoreReport> {
  const captureBrowser = createCaptureBrowser();
  try {
    return await runWithCaptureBrowser(options, captureBrowser);
  } finally {
    await captureBrowser.close();
  }
}

export async function runWithCaptureBrowser(
  options: CaptureOptions,
  captureBrowser: CaptureBrowser,
): Promise<ScoreReport> {
  const htmlSha256Before = validateCaptureInputs(options);
  const browser = await captureBrowser.capture(options);
  const htmlSha256After = sha256File(options.htmlPath);
  assertInputUnchanged(htmlSha256Before, htmlSha256After);
  assertExpectedInputSha(options.expectedHtmlSha256, htmlSha256After);
  const report = compareImages(browser.capturePath, options.krrPath, options.minScore);
  writeDiff(browser.capturePath, options.krrPath, path.join(options.outputDir, "diff.png"));
  fs.writeFileSync(
    path.join(options.outputDir, "scores.json"),
    `${JSON.stringify(
      {
        ...report,
        input: {
          htmlPath: options.htmlPath,
          htmlSha256: htmlSha256After,
          krrPath: options.krrPath,
          krrSha256: sha256File(options.krrPath),
        },
        browser,
        viewport: { width: options.width, height: options.height, scale: options.scale },
        colorScheme: "light",
        mode: options.mode,
        scrollY: options.scrollY,
      },
      null,
      2,
    )}\n`,
  );
  console.log(`score: ${report.score.toFixed(2)} (minimum ${options.minScore.toFixed(2)})`);
  console.log(`capture: ${browser.capturePath}`);
  console.log(`diff: ${path.join(options.outputDir, "diff.png")}`);
  return report;
}

if (import.meta.main) {
  run(parseOptions(process.argv.slice(2)))
    .then((report) => {
      process.exitCode = report.passed ? 0 : 1;
    })
    .catch((error: Error) => {
      console.error(error instanceof Error ? error.message : error);
      process.exitCode = 1;
    });
}
