import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { chromium } from "playwright";
import { z } from "zod";
import {
  collectFailedAssetResponses,
  compareImages,
  sha256File,
  waitForAssets,
} from "./reference-capture";
import { captureChromePlatformFonts } from "./visual-state-fidelity";
import { tocBinaryFromBuildReport } from "./toc-fidelity";

const TEST_NAME = "::frame_diagnostic::ignored_html_frame_and_font_audit_are_saved_together";
const FIXTURE = path.resolve("tests/fixtures/html/aspects/table.html");
const WIDTH = 620;
const HEIGHT = 900;
const FINAL_THRESHOLD = 99;
const BOTTOM_SCROLL_REQUEST = 1_000_000_000;
const VIEWPORT = { width: WIDTH, height: HEIGHT };

const fileSha = z.string().regex(/^[0-9a-f]{64}$/);
const point = z.tuple([z.number(), z.number()]);
const viewport = z.object({ width: z.literal(WIDTH), height: z.literal(HEIGHT) });

const score = z.object({
  score: z.number(),
  rmseScore: z.number(),
  maeScore: z.number(),
  minScore: z.literal(FINAL_THRESHOLD),
  passed: z.boolean(),
  dimensions: viewport,
});
const tableCase = viewport.extend({
  fixture: z.literal("table"),
  requestedScrollY: z.union([z.literal(0), z.literal(BOTTOM_SCROLL_REQUEST)]),
  chromeScrollY: z.number(),
  krrScrollY: z.number(),
  passed: z.boolean(),
  score,
});
const partialScores = z.object({
  scope: z.literal("partial"),
  viewports: z.tuple([viewport]),
  results: z.tuple([tableCase, tableCase]),
});
const glyphCapture = z.object({
  schema: z.literal("krr-html-glyph-paint-capture-v1"),
  status: z.enum(["captured", "empty", "overflow"]),
  complete: z.boolean(),
  rows: z.array(z.object({
    typefaceFamily: z.string(),
    typefaceStyle: z.string(),
    glyphIds: z.array(z.number().int()),
    origin: point,
    positions: z.array(point),
    localToDeviceColumnMajor: z.array(z.number()).length(16),
  })),
});
const faceSource = z.object({
  post_script_name: z.string(),
  families: z.array(z.string()),
  index: z.number().int(),
  bytes_sha256: fileSha.nullable(),
  style: z.string(),
  weight: z.number().int(),
});
const textSpan = z.object({
  requestAssociation: z.enum(["unique_text_match", "ambiguous_text_match", "unmatched_text"]),
  requested: z.object({
    text: z.string().nullable(),
    weight: z.number().int(),
    families: z.array(z.string()),
  }).nullable(),
  textAbsTransform: z.array(z.number()).length(6),
  glyphCount: z.number().int(),
  faces: z.array(z.object({ faceId: z.string(), glyphCount: z.number().int() })),
});
const frameAudit = z.object({
  sourceSha256: fileSha,
  actualBinarySha256: fileSha,
  rgbaSha256: fileSha,
  renderInputSvgSha256: fileSha,
  resolvedSvgSha256: fileSha,
  formalAcceptance: z.literal(false),
  viewport: viewport.extend({ scale: z.literal(1), scrollY: z.literal(0) }),
  glyphPaintCapture: glyphCapture,
  audit: z.object({
    finalGlyphPaintCalls: z.number().int().positive(),
    finalGlyphTrees: z.array(z.object({
      paintCall: z.number().int(),
      faces: z.array(z.object({ faceId: z.string(), source: faceSource.nullable() })),
      textSpans: z.array(textSpan),
    })).min(1),
  }),
});

function readJson(filePath: string): unknown {
  return JSON.parse(fs.readFileSync(filePath, "utf8"));
}

function diagnosticBinaryFromBuildReport(reportPath: string): { binary: string; testName: string } {
  const binary = tocBinaryFromBuildReport(reportPath);
  const listed = spawnSync(binary, ["--list", "--ignored"], { encoding: "utf8" });
  if (listed.status !== 0) throw new Error(`diagnostic test catalog failed with ${listed.status}`);
  const matches = listed.stdout
    .split(/\r?\n/)
    .map((line) => line.replace(/: test$/, "").trim())
    .filter((line) => line.endsWith(TEST_NAME));
  const [testName] = matches;
  if (matches.length !== 1 || testName === undefined) {
    throw new Error(`expected one frame diagnostic test, found ${matches.length}`);
  }
  return { binary, testName };
}

async function captureChrome(outputPath: string) {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const context = await browser.newContext({
      viewport: VIEWPORT,
      deviceScaleFactor: 1,
      colorScheme: "light",
    });
    try {
      const page = await context.newPage();
      const failedResponses: string[] = [];
      collectFailedAssetResponses(page, failedResponses);
      await page.goto(pathToFileURL(FIXTURE).href, { waitUntil: "networkidle" });
      await waitForAssets(page, failedResponses);
      const fonts = await captureChromePlatformFonts(page);
      const layout = await page.evaluate(() =>
        ["h1", "th", "td", ".badge", "strong", "small"].flatMap((selector) =>
          Array.from(document.querySelectorAll<HTMLElement>(selector)).map((element) => {
            const rect = element.getBoundingClientRect();
            const style = getComputedStyle(element);
            return {
              kind: selector,
              text: (element.textContent ?? "").trim().slice(0, 120),
              fontSize: style.fontSize,
              x: rect.x,
              y: rect.y,
              width: rect.width,
              height: rect.height,
            };
          }),
        ),
      );
      await page.screenshot({ path: outputPath, fullPage: false });
      return {
        browserVersion: browser.version(),
        selectedFonts: fonts.selectedFonts,
        fontIdentityComplete: fonts.unknownReasons.length === 0,
        layout,
      };
    } finally {
      await context.close();
    }
  } finally {
    await browser.close();
  }
}

function projectTextSpans(audit: z.infer<typeof frameAudit>["audit"]) {
  return audit.finalGlyphTrees.flatMap((tree) => {
    const sources = new Map(tree.faces.map((face) => [face.faceId, face.source]));
    return tree.textSpans.map((span) => ({
      ...span,
      paintCall: tree.paintCall,
      faces: span.faces.map(({ faceId, glyphCount }) => ({
        faceId,
        glyphCount,
        source: sources.get(faceId) ?? null,
      })),
    }));
  });
}

function rgbaSha256(png: string): string {
  const byteCount = WIDTH * HEIGHT * 4;
  const decoded = spawnSync("magick", [png, "-depth", "8", "RGBA:-"], {
    maxBuffer: byteCount + 64 * 1024,
  });
  if (decoded.status !== 0 || decoded.stdout.length !== byteCount) {
    throw new Error("cannot read the expected table frame pixels");
  }
  return createHash("sha256").update(decoded.stdout).digest("hex");
}

async function main(argv: string[]): Promise<void> {
  const [output, cargoReport] = argv;
  if (argv.length !== 2 || output === undefined || cargoReport === undefined) {
    throw new Error("usage: fidelity-table-font-diagnostic.ts OUTPUT_DIR BUILD_JSONL");
  }
  const outputDir = path.resolve(output);
  const partialScoresPath = path.join(outputDir, "partial-scores.json");
  const chromeReference = path.join(outputDir, "table-620x900-scroll-0", "chrome.png");
  const krrReference = path.join(outputDir, "krr", "table", "620x900-scale-1-scroll-0.png");
  for (const filePath of [partialScoresPath, chromeReference, krrReference]) {
    if (!fs.existsSync(filePath)) {
      throw new Error(`required single-fidelity output is missing: ${path.basename(filePath)}`);
    }
  }
  const partial = partialScores.parse(readJson(partialScoresPath));
  if (partial.results[0].requestedScrollY === partial.results[1].requestedScrollY ||
      partial.results.every((result) => result.passed)) {
    throw new Error("expected both scroll conditions and a failing table score");
  }
  const { binary, testName } = diagnosticBinaryFromBuildReport(cargoReport);
  const binarySha256 = sha256File(binary);
  const sourceSha = sha256File(FIXTURE);
  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), "krr-html-table-font-"));
  try {
    const diagnosticOutput = path.join(tempRoot, "frame-font-audit");
    const requestPath = path.join(tempRoot, "request.json");
    fs.writeFileSync(
      requestPath,
      JSON.stringify({
        input: FIXTURE,
        output: diagnosticOutput,
        ...VIEWPORT,
        expected_source_sha256: sourceSha,
      }),
      { flag: "wx" },
    );
    const chromePath = path.join(tempRoot, "chrome.png");
    const chrome = await captureChrome(chromePath);
    const env = { ...process.env, KRR_HTML_FONT_AUDIT_REQUEST: requestPath };
    const run = spawnSync(binary, ["--exact", "--ignored", testName], {
      cwd: path.resolve("."),
      env,
      encoding: "utf8",
    });
    if (run.status !== 0) throw new Error(`HTML frame diagnostic failed with ${run.status}`);
    const reportPath = path.join(diagnosticOutput, "report.json");
    const report = frameAudit.parse(readJson(reportPath));
    if (
      report.sourceSha256 !== sourceSha ||
      sha256File(FIXTURE) !== sourceSha ||
      report.actualBinarySha256 !== binarySha256 ||
      sha256File(binary) !== binarySha256 ||
      report.renderInputSvgSha256 !== sha256File(path.join(diagnosticOutput, "render-input.svg")) ||
      report.resolvedSvgSha256 !== sha256File(path.join(diagnosticOutput, "resolved-svg.svg"))
    ) {
      throw new Error("diagnostic table, test binary or SVG source changed");
    }
    const diagnosticFrame = path.join(diagnosticOutput, "frame.png");
    if (rgbaSha256(diagnosticFrame) !== report.rgbaSha256) {
      throw new Error("diagnostic PNG does not match the audited frame pixels");
    }
    const evidence = {
      schema: "krr-html-table-font-diagnostic-v1",
      formalAcceptance: false,
      input: { sha256: sourceSha, viewport: report.viewport },
      score: {
        partial,
        chromeVsExisting: compareImages(chromeReference, chromePath, FINAL_THRESHOLD),
        krrVsDiagnostic: compareImages(krrReference, diagnosticFrame, FINAL_THRESHOLD),
        chromeVsDiagnostic: compareImages(chromePath, diagnosticFrame, FINAL_THRESHOLD),
        chromePixelsUnchanged: rgbaSha256(chromeReference) === rgbaSha256(chromePath),
        krrPixelsUnchanged: rgbaSha256(krrReference) === report.rgbaSha256,
        existingChromeSha256: sha256File(chromeReference),
        capturedChromeSha256: sha256File(chromePath),
        krrSha256: sha256File(krrReference),
        diagnosticFrameSha256: sha256File(diagnosticFrame),
      },
      chrome,
      diagnostic: {
        reportSha256: sha256File(reportPath),
        frameRgbaSha256: report.rgbaSha256,
        renderInputSha256: report.renderInputSvgSha256,
        resolvedSvgSha256: report.resolvedSvgSha256,
        actualBinarySha256: binarySha256,
        finalGlyphPaintCalls: report.audit.finalGlyphPaintCalls,
        glyphPaintCapture: {
          ...report.glyphPaintCapture,
          rows: report.glyphPaintCapture.rows.map(({ glyphIds, ...row }) => ({
            ...row,
            glyphCount: glyphIds.length,
          })),
        },
        textSpans: projectTextSpans(report.audit),
      },
    };
    fs.writeFileSync(path.join(outputDir, "table-font-diagnostic.json"), `${JSON.stringify(evidence, null, 2)}\n`, { flag: "wx" });
  } finally {
    fs.rmSync(tempRoot, { recursive: true, force: true });
  }
}

if (import.meta.main) {
  main(process.argv.slice(2)).catch((error: unknown) => {
    console.error(error instanceof Error ? error.message : String(error));
    process.exitCode = 1;
  });
}
