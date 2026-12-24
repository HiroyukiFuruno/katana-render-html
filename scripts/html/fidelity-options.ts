import fs from "node:fs";
import path from "node:path";
import { type FidelityPhase, fidelityThresholdForPhase } from "./fidelity-phase";
import { type SuiteOptions, type SuiteScope, type SuiteViewport, VIEWPORTS } from "./fidelity-model";

export function parseSuiteOptions(argv: string[]): SuiteOptions {
  const values = suiteArgumentValues(argv);
  const binary = values.get("--binary");
  if (!binary) throw new Error("Missing required option: --binary");
  const { input, inputs } = parseInputOptions(values);
  const { phase, minScore } = parseThresholdOptions(values);
  return {
    phase,
    ...parseTocBuildReport(values),
    binary: path.resolve(binary),
    input: input ? path.resolve(input) : null,
    inputs,
    output: path.resolve(values.get("--output") ?? "tmp/html-chrome-fidelity-suite"),
    minScore,
    ...parseViewportOption(values),
  };
}

function parseInputOptions(values: Map<string, string>): {
  input: string | null;
  inputs: string;
} {
  const input = values.get("--input") ?? null;
  if (input && values.has("--inputs")) throw new Error("Use only one of --input and --inputs");
  return {
    input,
    inputs: path.resolve(values.get("--inputs") ?? "tests/fixtures/html"),
  };
}

function parseThresholdOptions(values: Map<string, string>): {
  phase: FidelityPhase;
  minScore: number;
} {
  const phase = (values.get("--phase") ?? "final") as FidelityPhase;
  const defaultScore = phase === "interim" ? "90" : phase === "release95" ? "95" : "99";
  const minScore = Number(values.get("--min-score") ?? defaultScore);
  if (!Number.isFinite(minScore) || minScore < 0 || minScore > 100) {
    throw new Error("--min-score must be between 0 and 100");
  }
  fidelityThresholdForPhase(phase, minScore);
  return { phase, minScore };
}

function parseTocBuildReport(values: Map<string, string>): Pick<SuiteOptions, "tocBuildReport"> {
  const report = values.get("--toc-build-report");
  return report ? { tocBuildReport: path.resolve(report) } : {};
}

function parseViewportOption(values: Map<string, string>): Pick<SuiteOptions, "viewport"> {
  if (!values.has("--viewport")) return {};
  const value = values.get("--viewport");
  if (!value) throw new Error("--viewport requires WIDTHxHEIGHT");
  return { viewport: parseViewport(value) };
}

export function scopedOutputFilename(scope: SuiteScope, filename: string): string {
  return scope === "partial" ? `partial-${filename}` : filename;
}

function parseViewport(value: string): SuiteViewport {
  const match = value.match(/^(\d+)x(\d+)$/);
  const width = match?.[1] ? Number(match[1]) : NaN;
  const height = match?.[2] ? Number(match[2]) : NaN;
  const viewport = VIEWPORTS.find(
    (candidate) => candidate.width === width && candidate.height === height,
  );
  if (!viewport) {
    const supported = VIEWPORTS.map(
      ({ width: candidateWidth, height: candidateHeight }) =>
        `${candidateWidth}x${candidateHeight}`,
    ).join(", ");
    throw new Error(`--viewport must match a supported viewport: ${supported}`);
  }
  return viewport;
}

function suiteArgumentValues(argv: string[]): Map<string, string> {
  const values = new Map<string, string>();
  const allowed = new Set([
    "--binary",
    "--input",
    "--inputs",
    "--output",
    "--min-score",
    "--toc-build-report",
    "--phase",
    "--viewport",
  ]);
  for (let index = 0; index < argv.length; index += 2) {
    const name = argv.at(index);
    const value = argv.at(index + 1);
    if (!name || !allowed.has(name) || value === undefined || value.startsWith("--")) {
      throw new Error(`Invalid suite argument near index ${index}`);
    }
    values.set(name, value);
  }
  return values;
}

export function inputFiles(options: SuiteOptions): string[] {
  if (options.input) return [options.input];
  if (!fs.statSync(options.inputs).isDirectory())
    throw new Error(`HTML input directory is missing: ${options.inputs}`);
  return collectHtmlFiles(options.inputs).sort();
}

export function collectHtmlFiles(directory: string): string[] {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    if (entry.name.startsWith(".")) return [];
    const entryPath = path.join(directory, entry.name);
    if (entry.isDirectory()) return collectHtmlFiles(entryPath);
    return entry.isFile() && entry.name.endsWith(".html") ? [entryPath] : [];
  });
}

export function suiteScope(options: SuiteOptions): {
  scope: SuiteScope;
  viewports: readonly SuiteViewport[];
} {
  return options.viewport
    ? { scope: "partial", viewports: [options.viewport] }
    : { scope: "full", viewports: VIEWPORTS };
}
