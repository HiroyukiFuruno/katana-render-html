import fs from "node:fs";
import path from "node:path";
import { fidelityThresholdForPhase } from "./fidelity-phase";
import { type CaseResult, type ProbeResult, SCROLLS, type SuiteOptions, type VIEWPORTS } from "./fidelity-model";
import { inputFiles, parseSuiteOptions, suiteScope } from "./fidelity-options";
import { writeSuiteOutputs, writeVisualCatalogResults } from "./fidelity-reports";
import { runCaptures, type WidthJob } from "./fidelity-scheduling";
import { runViewport } from "./fidelity-viewport";
import { assertExactlyOneReportedInputSha, assertInputUnchanged, sha256File } from "./reference-capture";
import { tocBinaryFromBuildReport, tocProbePath } from "./toc-fidelity";
import { captureWritingModeEvidence } from "./writing-mode-geometry-capture";

export type { SuiteOptions } from "./fidelity-model";
export { collectHtmlFiles, parseSuiteOptions, scopedOutputFilename } from "./fidelity-options";
export { scrollPositionsMatch, validateViewportScrollCoverage } from "./fidelity-comparison";
export { visualFeatureStatus, visualCaseStatus } from "./fidelity-reports";

export function assertBinaryUnchanged(expected: string, actual: string): void {
  if (expected !== actual) throw new Error("KRR probe binary changed during capture");
}

export function runProbe(
  options: SuiteOptions,
  input: string,
  output: string,
  viewport: (typeof VIEWPORTS)[number],
  scrolls: ReadonlyArray<{ name: string; requested: number }> = SCROLLS,
): ProbeResult {
  const htmlSha256Before = sha256File(input);
  const binarySha256Before = sha256File(options.binary);
  const result = Bun.spawnSync([
    options.binary,
    "--input",
    input,
    "--output",
    output,
    "--width",
    String(viewport.width),
    "--height",
    String(viewport.height),
    "--scale",
    "1",
    ...scrolls.flatMap(({ requested }) => ["--scroll-y", String(requested)]),
  ]);
  if (result.exitCode !== 0)
    throw new Error(`KRR probe failed: ${new TextDecoder().decode(result.stderr)}`);
  assertBinaryUnchanged(binarySha256Before, sha256File(options.binary));
  const htmlSha256After = sha256File(input);
  assertInputUnchanged(htmlSha256Before, htmlSha256After);
  const actual = new Map<string, number>();
  const reportedHtmlSha256 = assertExactlyOneReportedInputSha(
    new TextDecoder().decode(result.stdout),
    htmlSha256After,
  );
  for (const line of new TextDecoder().decode(result.stdout).split(/\r?\n/)) {
    const match = line.match(/png=(\S+).*scroll_y=([-+]?\d+(?:\.\d+)?)/);
    if (!match?.[1] || !match[2]) continue;
    const requested = scrolls.find(({ requested }) =>
      match[1]?.includes(`scroll-${requested}.png`),
    );
    if (requested) actual.set(requested.name, Number(match[2]));
  }
  if (actual.size !== scrolls.length)
    throw new Error(`KRR probe did not report all scroll samples for ${input}`);
  return { scrolls: actual, htmlSha256: reportedHtmlSha256 };
}

export async function runSuite(options: SuiteOptions): Promise<CaseResult[]> {
  const phase = options.phase ?? "final";
  const threshold = fidelityThresholdForPhase(phase, options.minScore);
  const binarySha256 = sha256File(options.binary);
  const tocBinary = options.tocBuildReport
    ? tocBinaryFromBuildReport(options.tocBuildReport)
    : tocProbePath(options.binary);
  const tocBinarySha256 = fs.existsSync(tocBinary) ? sha256File(tocBinary) : null;
  const { scope, viewports } = suiteScope(options);
  fs.mkdirSync(path.join(options.output, "krr"), { recursive: true });
  const writingModeVerified = !options.input && options.tocBuildReport && tocBinarySha256;
  if (writingModeVerified) {
    await captureWritingModeEvidence(tocBinary, options.output);
    assertBinaryUnchanged(writingModeVerified, sha256File(tocBinary));
  }
  const results = await runCaptures(
    { options, inputs: inputFiles(options), binarySha256, tocBinarySha256 },
    viewports,
    runWidth,
  );
  writeSuiteOutputs(
    options,
    phase,
    threshold,
    scope,
    viewports,
    binarySha256,
    tocBinarySha256,
    results,
  );
  if (!options.input)
    writeVisualCatalogResults(
      options.output,
      results,
      phase,
      threshold,
      scope,
      viewports,
      Boolean(writingModeVerified),
    );
  const passed = results.length > 0 && results.every((result) => result.passed);
  console.log(`cases: ${results.length}`);
  console.log(
    `minimum score: ${Math.min(...results.map((result) => result.score.score)).toFixed(2)}`,
  );
  console.log(`passed: ${passed}`);
  return results;
}

export async function runWidth(job: WidthJob): Promise<CaseResult[][]> {
  const { inputs, options, viewport, binarySha256, tocBinarySha256 } = job;
  const groups: CaseResult[][] = [];
  for (const input of inputs) {
    assertBinaryUnchanged(binarySha256, sha256File(options.binary));
    const rows = await runViewport(runProbe, options, input, viewport, tocBinarySha256);
    assertBinaryUnchanged(binarySha256, sha256File(options.binary));
    groups.push(rows);
  }
  return groups;
}

if (import.meta.main) {
  runSuite(parseSuiteOptions(process.argv.slice(2)))
    .then((results) => {
      process.exitCode = results.length > 0 && results.every((result) => result.passed) ? 0 : 1;
    })
    .catch((error) => {
      console.error(error instanceof Error ? error.message : error);
      process.exitCode = 1;
    });
}
