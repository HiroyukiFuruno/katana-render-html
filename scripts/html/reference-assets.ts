import type { Page } from "playwright";

export type ImageFailurePolicy = "complete" | "natural-width";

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
