import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { type Browser, chromium } from "playwright";
import { collectFailedAssetResponses, waitForAssets } from "./reference-assets";
import type { CaptureOptions } from "./reference-capture-options";
import { waitForScrollPaint } from "./scroll-settle";

interface BrowserMetadata {
  name: string;
  version: string;
  actualScrollY: number;
}

export interface CaptureBrowser {
  capture(options: CaptureOptions): Promise<BrowserMetadata & { capturePath: string }>;
  close(): Promise<void>;
}

async function captureWithBrowser(
  browser: Browser,
  options: CaptureOptions,
): Promise<BrowserMetadata & { capturePath: string }> {
  if (options.mode === "full-page") {
    throw new Error(
      "Full-page capture requires a KRR full-page reference route; use viewport or scroll mode",
    );
  }
  fs.mkdirSync(options.outputDir, { recursive: true });
  const capturePath = path.join(options.outputDir, "chrome.png");
  const context = await browser.newContext({
    viewport: { width: options.width, height: options.height },
    deviceScaleFactor: options.scale,
    colorScheme: "light",
  });
  try {
    const page = await context.newPage();
    const failedResponses: string[] = [];
    collectFailedAssetResponses(page, failedResponses);
    await page.goto(pathToFileURL(options.htmlPath).href, { waitUntil: "networkidle" });
    await waitForAssets(page, failedResponses);
    if (options.mode === "scroll") {
      await page.evaluate((y) => window.scrollTo(0, y), options.scrollY);
      await page.waitForFunction((requested) => {
        const scrollingElement = document.scrollingElement;
        const maxScrollY = Math.max(
          0,
          (scrollingElement?.scrollHeight ?? document.documentElement.scrollHeight) -
            window.innerHeight,
        );
        const target = Math.min(Math.max(requested, 0), maxScrollY);
        return Math.abs(window.scrollY - target) <= 1;
      }, options.scrollY);
      await waitForScrollPaint(page);
    }
    await page.screenshot({ path: capturePath, fullPage: false });
    const version = browser.version();
    const actualScrollY = await page.evaluate(() => window.scrollY);
    return { name: "Google Chrome", version, actualScrollY, capturePath };
  } finally {
    await context.close();
  }
}

export function createCaptureBrowser(): CaptureBrowser {
  let browser: Browser | undefined;
  return {
    async capture(options) {
      browser ??= await chromium.launch({ channel: "chrome", headless: true });
      return captureWithBrowser(browser, options);
    },
    async close() {
      if (browser === undefined) return;
      const current = browser;
      browser = undefined;
      await current.close();
    },
  };
}
