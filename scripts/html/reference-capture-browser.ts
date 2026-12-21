import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { type Browser, chromium, type Page } from "playwright";
import type {
  BrowserMetadata,
  CaptureOptions,
  ImageFailurePolicy,
} from "./reference-capture-types";

export function assertNoFailedAssets(failedAssets: string[]): void {
  if (failedAssets.length > 0) {
    throw new Error(`HTML asset loading failed: ${failedAssets.join(", ")}`);
  }
}

export function collectFailedAssetResponses(page: Page, failedResponses: string[]): void {
  page.on("response", (response) => {
    if (
      response.status() >= 400 &&
      /\.(?:css|gif|ico|jpe?g|png|svg|ttf|otf|woff2?)(?:\?|$)/i.test(response.url())
    ) {
      failedResponses.push(`${response.status()} ${response.url()}`);
    }
  });
}

export function failedAssetUrls(
  assets: {
    images: Array<{ currentSrc: string; complete: boolean; naturalWidth: number }>;
    fonts: string[];
  },
  imagePolicy: ImageFailurePolicy = "complete",
): string[] {
  return [
    ...assets.images
      .filter(
        (image) =>
          image.currentSrc.length > 0 &&
          (image.naturalWidth === 0 || (imagePolicy === "complete" && !image.complete)),
      )
      .map((image) => image.currentSrc),
    ...assets.fonts,
  ];
}

export async function waitForAssets(
  page: Page,
  failedResponses: string[],
  imagePolicy: ImageFailurePolicy = "complete",
): Promise<void> {
  await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all(
      Array.from(document.images).map(async (image) => {
        if (image.complete) return;
        await new Promise<void>((resolve) => {
          image.addEventListener("load", () => resolve(), { once: true });
          image.addEventListener("error", () => resolve(), { once: true });
        });
      }),
    );
  });
  const failedAssets = await page.evaluate(() => {
    const images = Array.from(document.images).map((image) => ({
      currentSrc: image.currentSrc,
      complete: image.complete,
      naturalWidth: image.naturalWidth,
    }));
    const failedFonts = Array.from(document.fonts)
      .filter((font) => font.status === "error")
      .map((font) => font.family);
    return { images, fonts: failedFonts };
  });
  failedResponses.push(...failedAssetUrls(failedAssets, imagePolicy));
  assertNoFailedAssets(failedResponses);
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
