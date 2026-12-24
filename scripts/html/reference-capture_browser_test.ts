import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test as base, expect } from "playwright/test";
import {
  type CaptureBrowser,
  type CaptureOptions,
  createCaptureBrowser,
  runWithCaptureBrowser,
  sha256File,
} from "./reference-capture";

type CaptureSite = {
  directory: string;
  htmlPath: string;
  brokenHtmlPath: string;
  missingHtmlPath: string;
  krrPath: string;
  options: (outputDir: string, htmlPathValue?: string) => CaptureOptions;
};

const test = base.extend<{ captureSite: CaptureSite & { captureBrowser: CaptureBrowser } }>({
  captureSite: [
    async ({ browserName }, use) => {
      expect(browserName).toBe("chromium");
      const directory = fs.mkdtempSync(path.join(os.tmpdir(), "krr-browser-reuse-"));
      const captureBrowser = createCaptureBrowser();
      try {
        const site = prepareCaptureSite(directory);
        const first = await captureBrowser.capture(site.options(path.join(directory, "first")));
        fs.copyFileSync(first.capturePath, site.krrPath);
        await use({ ...site, captureBrowser });
      } finally {
        try {
          await captureBrowser.close();
        } finally {
          fs.rmSync(directory, { recursive: true, force: true });
        }
      }
    },
    // Chrome起動と初回の基準PNG取得に、操作・採点の検査とは別の時間枠を与える。
    { timeout: 10_000 },
  ],
});

function prepareCaptureSite(directory: string): CaptureSite {
  const htmlPath = path.join(directory, "fixture.html");
  const brokenHtmlPath = path.join(directory, "broken.html");
  const missingHtmlPath = path.join(directory, "missing.html");
  const krrPath = path.join(directory, "reference.png");
  const html =
    "<!doctype html><style>body{margin:0;background:white;color:black;font:24px sans-serif}</style>" +
    "<body><script>localStorage.count = String(Number(localStorage.count || 0) + 1);" +
    "document.body.append(localStorage.count)</script></body>";
  fs.writeFileSync(htmlPath, html);
  fs.writeFileSync(
    brokenHtmlPath,
    html.replace("</body>", '<img src="/missing-resource.png"></body>'),
  );
  const options = (outputDir: string, htmlPathValue = htmlPath): CaptureOptions => ({
    htmlPath: htmlPathValue,
    krrPath,
    outputDir,
    width: 320,
    height: 200,
    scale: 1,
    mode: "viewport",
    scrollY: 0,
    minScore: 99,
  });
  return { directory, htmlPath, brokenHtmlPath, missingHtmlPath, krrPath, options };
}

test("static capture isolates contexts, scores real PNGs, and survives a failed case", async ({
  captureSite: { directory, htmlPath, brokenHtmlPath, missingHtmlPath, options, captureBrowser },
}) => {
  await expect(
    runWithCaptureBrowser(options(path.join(directory, "broken"), brokenHtmlPath), captureBrowser),
  ).rejects.toThrow("asset loading failed");
  const report = await runWithCaptureBrowser(
    options(path.join(directory, "scored")),
    captureBrowser,
  );
  const scores = JSON.parse(
    fs.readFileSync(path.join(directory, "scored", "scores.json"), "utf8"),
  ) as { score: number; browser: { actualScrollY: number }; input: { htmlSha256: string } };
  expect(report.passed).toBe(true);
  expect(scores.score).toBe(100);
  expect(scores.browser.actualScrollY).toBe(0);
  expect(scores.input.htmlSha256).toBe(sha256File(htmlPath));
  await expect(
    runWithCaptureBrowser(
      options(path.join(directory, "missing"), missingHtmlPath),
      captureBrowser,
    ),
  ).rejects.toThrow("HTML input does not exist");
});

test("scroll capture waits for a CSS transition to settle", async ({
  captureSite: { directory, captureBrowser, options },
}) => {
  const settledHtmlPath = path.join(directory, "settled-transition.html");
  const transitionHtmlPath = path.join(directory, "scroll-transition.html");
  const settledPanel =
    '<div class="panel settled"></div><div class="spacer"></div>';
  const transitionPanel =
    '<div class="panel"></div><div class="spacer"></div><script>' +
    'addEventListener("scroll", () => document.querySelector(".panel")?.classList.add("settled"), { once: true });' +
    "</script>";
  const page = (content: string) =>
    "<!doctype html><style>" +
    "html,body{margin:0;height:1200px;background:white}" +
    ".panel{position:fixed;inset:0 0 auto;width:100%;height:80px;background:rgb(20,20,20);transition:background-color 400ms linear}" +
    ".panel.settled{background:rgb(20,180,80)}.spacer{height:1200px}" +
    `</style>${content}`;
  fs.writeFileSync(settledHtmlPath, page(settledPanel));
  fs.writeFileSync(transitionHtmlPath, page(transitionPanel));
  const captureOptions = (outputDir: string, htmlPath: string): CaptureOptions => ({
    ...options(outputDir, htmlPath),
    mode: "scroll",
    scrollY: 160,
  });
  const expected = await captureBrowser.capture(
    captureOptions(path.join(directory, "settled"), settledHtmlPath),
  );
  const actual = await captureBrowser.capture(
    captureOptions(path.join(directory, "transition"), transitionHtmlPath),
  );
  expect(sha256File(actual.capturePath)).toBe(sha256File(expected.capturePath));
});
