import { chromium } from "playwright";

export function observerLanguageArgument(language: string): string {
  const [canonical] = Intl.getCanonicalLocales(language);
  if (!canonical) throw new Error("Chrome did not report a language");
  return `--lang=${canonical}`;
}

export function assertObserverLanguage(argv: readonly string[], language: string): void {
  const switches = argv.filter((arg) => arg === "--lang" || arg.startsWith("--lang="));
  if (switches.length !== 1 || switches[0] !== observerLanguageArgument(language))
    throw new Error("Font observer language differs from the Chrome reference");
}

async function readChromeLanguage(): Promise<string> {
  // 書体の選択にはページ単位の locale が反映されない。通常の採点に使う Chrome の
  // 既定言語を読み、計測用ブラウザの起動時に揃える。HTML の lang は変更しない。
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const page = await browser.newPage();
    return await page.evaluate(() => navigator.language);
  } finally {
    await browser.close();
  }
}

let referenceLanguage: Promise<string> | undefined;

export function chromeReferenceLanguage(): Promise<string> {
  referenceLanguage ??= readChromeLanguage();
  return referenceLanguage;
}
