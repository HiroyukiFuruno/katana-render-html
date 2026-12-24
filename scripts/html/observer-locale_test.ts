import { describe, expect, test } from "bun:test";
import { assertObserverLanguage, observerLanguageArgument } from "./observer-locale";

describe("observer locale arguments", () => {
  test("canonicalizes supported BCP47 language tags", () => {
    expect(observerLanguageArgument("ja")).toBe("--lang=ja");
    expect(observerLanguageArgument("en-us")).toBe("--lang=en-US");
    expect(observerLanguageArgument("zh-Hant-TW")).toBe("--lang=zh-Hant-TW");
  });

  test("rejects empty, padded, malformed, and injected language values", () => {
    for (const language of [
      "",
      " ",
      " ja",
      "ja ",
      "en_US",
      "not a language",
      "ja --lang=en",
      "--lang=ja",
      "ja\n--lang=en",
    ]) {
      expect(() => observerLanguageArgument(language)).toThrow();
    }
  });

  test("accepts exactly one canonical language argument", () => {
    expect(() => assertObserverLanguage(["bun", "observer.ts", "--lang=ja"], "ja")).not.toThrow();
    expect(() =>
      assertObserverLanguage(["bun", "observer.ts", "--headless", "--lang=en-US"], "en-us"),
    ).not.toThrow();
    expect(() =>
      assertObserverLanguage(["bun", "observer.ts", "--lang=zh-Hant-TW"], "zh-Hant-TW"),
    ).not.toThrow();
  });

  test("rejects missing or non-canonical language arguments", () => {
    const cases: readonly [readonly string[], string][] = [
      [["bun", "observer.ts"], "ja"],
      [["bun", "observer.ts", "--lang=en-US"], "ja"],
      [["bun", "observer.ts", "--lang=ja", "--lang=ja"], "ja"],
      [["bun", "observer.ts", "--lang"], "ja"],
      [["bun", "observer.ts", "--lang", "ja"], "ja"],
      [["bun", "observer.ts", "--lang=ja", "--lang=en-US"], "ja"],
    ];
    for (const [argv, language] of cases) {
      expect(() => assertObserverLanguage(argv, language)).toThrow();
    }
  });
});
