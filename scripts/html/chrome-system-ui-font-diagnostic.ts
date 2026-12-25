import { chromium } from "playwright";
import { captureChromePlatformFonts } from "./visual-state-fidelity";

const CASES = [
  ["en", 400],
  ["en", 700],
  ["ja", 400],
  ["ja", 700],
] as const;

type Face = {
  familyName: string;
  postScriptName: string;
  glyphCount: number;
  isCustomFont: boolean;
};

function projection(
  language: string,
  weight: number,
  browserVersion: string,
  observation: { selectedFonts: Face[]; unknownReasons: string[] },
) {
  return {
    schema: "krr-chrome-system-ui-font-diagnostic-v1",
    language,
    weight,
    browserVersion,
    text: "A日本",
    selectedFonts: observation.selectedFonts.map((font) => ({
      familyName: font.familyName,
      postScriptName: font.postScriptName,
      glyphCount: font.glyphCount,
      isCustomFont: font.isCustomFont,
    })),
    unknownReasonsCount: observation.unknownReasons.length,
  };
}

async function main(): Promise<void> {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const results: ReturnType<typeof projection>[] = [];
  try {
    const browserVersion = browser.version();
    for (const [language, weight] of CASES) {
      const page = await browser.newPage();
      try {
        await page.setContent(
          `<!doctype html><html lang="${language}"><body><p style="font-family:system-ui,sans-serif;font-weight:${weight}">A日本</p></body></html>`,
        );
        await page.evaluate(async () => document.fonts.ready);
        const observation = await captureChromePlatformFonts(page);
        const result = projection(language, weight, browserVersion, observation);
        console.log(JSON.stringify(result));
        results.push(result);
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
  if (results.length !== CASES.length) throw new Error("diagnostic case count mismatch");
  if (results.some((result) => result.selectedFonts.length === 0))
    throw new Error("Chrome returned no selected platform font");
  if (results.some((result) => result.unknownReasonsCount !== 0))
    throw new Error("Chrome platform-font observation is unknown");
}

main().catch(() => {
  console.error("Chrome system-ui font diagnostic failed");
  process.exitCode = 1;
});
