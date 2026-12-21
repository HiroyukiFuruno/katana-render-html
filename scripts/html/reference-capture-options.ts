import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { CaptureOptions } from "./reference-capture-types";

export function parseOptions(argv: string[]): CaptureOptions {
  const knownOptions = new Set([
    "--html",
    "--krr",
    "--output",
    "--width",
    "--height",
    "--scale",
    "--mode",
    "--scroll-y",
    "--min-score",
  ]);
  for (let index = 0; index < argv.length; index += 1) {
    const argument = argv.at(index);
    if (argument === undefined || !knownOptions.has(argument)) {
      throw new Error(`Invalid CLI argument at index ${index}: ${argument}`);
    }
    const value = argv.at(index + 1);
    if (value === undefined || value.startsWith("--")) {
      throw new Error(`Missing value for CLI argument: ${argument}`);
    }
    index += 1;
  }
  const get = (name: string, fallback?: string): string => {
    const index = argv.indexOf(name);
    const value = index >= 0 ? argv.at(index + 1) : undefined;
    if (value !== undefined) return value;
    if (fallback !== undefined) return fallback;
    throw new Error(`Missing required option: ${name}`);
  };
  const number = (name: string, fallback: number, minimum = 0, integer = false): number => {
    const value = Number(get(name, String(fallback)));
    if (!Number.isFinite(value) || value < minimum || (integer && !Number.isInteger(value)))
      throw new Error(`Invalid number option: ${name}`);
    return value;
  };
  const mode = get("--mode", "viewport");
  if (mode !== "viewport" && mode !== "full-page" && mode !== "scroll") {
    throw new Error(`Invalid capture mode: ${mode}`);
  }
  const minScore = number("--min-score", 99, 0);
  if (minScore > 100) throw new Error("Invalid number option: --min-score");
  return {
    htmlPath: path.resolve(get("--html")),
    krrPath: path.resolve(get("--krr")),
    outputDir: path.resolve(get("--output", "tmp/html-chrome-fidelity")),
    width: number("--width", 1280, 1, true),
    height: number("--height", 720, 1, true),
    scale: number("--scale", 1, 0.1),
    mode,
    scrollY: number("--scroll-y", 0, 0, true),
    minScore,
  };
}

export function sha256File(filePath: string): string {
  return createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

export function assertInputUnchanged(before: string, after: string): void {
  if (before !== after) throw new Error("HTML input changed while capture was running");
}

export function assertExpectedInputSha(expected: string | undefined, actual: string): void {
  if (expected !== undefined && expected !== actual) {
    throw new Error(`HTML input SHA changed: expected ${expected}, got ${actual}`);
  }
}

export function assertExactlyOneReportedInputSha(output: string, expected: string): string {
  const matches = [...output.matchAll(/source_sha256=([0-9a-f]{64})\b/gi)];
  const actual = matches[0]?.[1]?.toLowerCase();
  if (matches.length !== 1 || actual === undefined) {
    throw new Error("KRR probe did not report exactly one source SHA");
  }
  assertExpectedInputSha(expected, actual);
  return actual;
}
