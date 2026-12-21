import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { chromium } from "playwright";
import { collectFailedAssetResponses, sha256File, waitForAssets } from "./reference-capture";
import {
  assertScrollCoverage, buildScrollPlan, type MeasureScrollCoverageInput, type ScrollCoverageManifest,
  TOC_LINK_SELECTOR, type TocEvidence,
} from "./scroll-plan";
import { waitForAnchorSettled, waitForScrollSettled } from "./scroll-settle";

export {
  assertScrollCoverage, BOTTOM_SCROLL_REQUEST, buildScrollPlan, type MeasureScrollCoverageInput,
  type ScrollCoverageManifest, type ScrollRequest, type ScrollViewport, TOC_LINK_SELECTOR, type TocEvidence,
} from "./scroll-plan";

export async function measureScrollCoverage(
  input: MeasureScrollCoverageInput,
): Promise<ScrollCoverageManifest> {
  const htmlPath = path.resolve(input.htmlPath);
  const before = sha256File(htmlPath);
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const context = await browser.newContext({
      viewport: input.viewport,
      deviceScaleFactor: 1,
      colorScheme: "light",
    });
    const page = await context.newPage();
    const failedResponses: string[] = [];
    collectFailedAssetResponses(page, failedResponses);
    await page.goto(pathToFileURL(htmlPath).href, { waitUntil: "networkidle" });
    await waitForAssets(page, failedResponses);
    const documentInfo = await page.evaluate((selector) => {
      const scrolling = document.scrollingElement;
      const maxScrollY = Math.max(0, (scrolling?.scrollHeight ?? 0) - window.innerHeight);
      const links = [...document.querySelectorAll<HTMLAnchorElement>(selector)].map((link) => {
        const href = link.getAttribute("href") ?? "";
        const id = decodeURIComponent(href.slice(1));
        const target = id ? document.getElementById(id) : null;
        return {
          href,
          text: link.textContent?.trim() ?? "",
          targetId: target?.id ?? null,
          targetExists: target !== null,
          targetY: target ? target.getBoundingClientRect().top + window.scrollY : null,
        };
      });
      return {
        scrollHeight: scrolling?.scrollHeight ?? document.documentElement.scrollHeight,
        maxScrollY,
        links,
      };
    }, TOC_LINK_SELECTOR);
    const targetScrollYs = documentInfo.links.flatMap((link) =>
      link.targetY === null ? [] : [Math.max(0, link.targetY - input.viewport.height * 0.2)],
    );
    const plan = buildScrollPlan(documentInfo.maxScrollY, input.viewport.height, targetScrollYs);
    const scrolls: ScrollCoverageManifest["scrolls"] = [];
    const scrollDirectory = path.join(input.outputDir, "scroll");
    fs.mkdirSync(scrollDirectory, { recursive: true });
    for (const request of plan) {
      const actual = await waitForScrollSettled(page, request.requested);
      const capturePath = path.join(
        scrollDirectory,
        `${scrolls.length.toString().padStart(3, "0")}.png`,
      );
      await page.screenshot({ path: capturePath, fullPage: false });
      scrolls.push({ ...request, actual, capturePath });
    }
    assertScrollCoverage(
      scrolls.map((item) => item.actual),
      documentInfo.maxScrollY,
      input.viewport.height,
    );
    const toc: TocEvidence[] = [];
    const links = page.locator(TOC_LINK_SELECTOR);
    for (let index = 0; index < documentInfo.links.length; index += 1) {
      const source = documentInfo.links[index];
      if (!source) continue;
      await page.evaluate(() => window.scrollTo(0, 0));
      await links.nth(index).click({ noWaitAfter: true });
      await waitForAnchorSettled(page, source.href);
      const evidence = await page.evaluate(() => {
        const hash = window.location.hash;
        const id = decodeURIComponent(hash.replace(/^#/, ""));
        const target = id ? document.getElementById(id) : null;
        const rect = target?.getBoundingClientRect() ?? null;
        return {
          hash,
          actualScrollY: window.scrollY,
          targetTop: rect?.top ?? null,
          targetVisible: rect !== null && rect.bottom >= 0 && rect.top <= window.innerHeight,
        };
      });
      const capturePath = path.join(
        input.outputDir,
        "toc",
        `${String(index).padStart(3, "0")}.png`,
      );
      fs.mkdirSync(path.dirname(capturePath), { recursive: true });
      await page.screenshot({ path: capturePath, fullPage: false });
      toc.push({
        index,
        href: source.href,
        text: source.text,
        targetId: source.targetId,
        targetExists: source.targetExists,
        ...evidence,
        requestedScrollY: source.targetY ?? 0,
        capturePath,
        viewport: input.viewport,
      });
    }
    await context.close();
    const after = sha256File(htmlPath);
    if (before !== after) throw new Error("HTML input changed while measuring scroll coverage");
    const entries = toc.map((entry) => ({
      destination: entry.targetId ?? entry.href.replace(/^#/, ""),
      hash: entry.hash,
      scrollY: entry.actualScrollY,
      capturePath: entry.capturePath,
      targetVisible: entry.targetVisible,
    }));
    const manifest: ScrollCoverageManifest = {
      htmlPath,
      htmlSha256: after,
      viewport: { ...input.viewport, scale: 1 },
      scrollHeight: documentInfo.scrollHeight,
      maxScrollY: documentInfo.maxScrollY,
      scrolls,
      toc,
      entries,
      coverage: {
        positions: scrolls.map((item) => item.actual),
        gapLimit: input.viewport.height * 0.8,
      },
    };
    fs.mkdirSync(input.outputDir, { recursive: true });
    fs.writeFileSync(
      path.join(input.outputDir, "scroll-coverage.json"),
      `${JSON.stringify(manifest, null, 2)}\n`,
    );
    return manifest;
  } finally {
    await browser.close();
  }
}
