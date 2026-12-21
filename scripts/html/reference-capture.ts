import fs from "node:fs";
import path from "node:path";
import { type CaptureBrowser, createCaptureBrowser } from "./reference-capture-browser";
import { compareImages, writeDiff } from "./reference-capture-image";
import {
  assertExpectedInputSha,
  assertInputUnchanged,
  parseOptions,
  sha256File,
} from "./reference-capture-options";
import type { CaptureOptions, ScoreReport } from "./reference-capture-types";

export {
  assertNoFailedAssets,
  type CaptureBrowser,
  collectFailedAssetResponses,
  createCaptureBrowser,
  failedAssetUrls,
  waitForAssets,
} from "./reference-capture-browser";
export { compareImages, parseMetricOutput, scoreFromErrors } from "./reference-capture-image";
export {
  assertExactlyOneReportedInputSha,
  assertExpectedInputSha,
  assertInputUnchanged,
  parseOptions,
  sha256File,
} from "./reference-capture-options";
export type {
  CaptureMode,
  CaptureOptions,
  ImageFailurePolicy,
  ImageSize,
  ScoreReport,
} from "./reference-capture-types";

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
