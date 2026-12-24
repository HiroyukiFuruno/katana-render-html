import type { FidelityPhase } from "./fidelity-phase";
import type { ScoreReport } from "./reference-capture";

export const VIEWPORTS = [
  { width: 1280, height: 900 },
  { width: 960, height: 720 },
  { width: 620, height: 900 },
] as const;
export type SuiteViewport = (typeof VIEWPORTS)[number];
export type SuiteScope = "full" | "partial";
export const BOTTOM_SCROLL_REQUEST = 1_000_000_000;
export const SCROLLS = [
  { name: "0", requested: 0 },
  { name: "600", requested: 600 },
  { name: "1800", requested: 1800 },
  { name: "bottom", requested: BOTTOM_SCROLL_REQUEST },
] as const;

export interface SuiteOptions {
  tocBuildReport?: string;
  binary: string;
  input: string | null;
  inputs: string;
  output: string;
  minScore: number;
  phase?: FidelityPhase;
  viewport?: SuiteViewport;
}

export interface CaseResult {
  fixture: string;
  width: number;
  height: number;
  requestedScrollY: number;
  krrScrollY: number;
  chromeScrollY: number;
  score: ScoreReport;
  passed: boolean;
  outputDir: string;
  error?: string;
}

export interface ProbeResult {
  scrolls: Map<string, number>;
  htmlSha256: string;
}

export function scrollLabel(scroll: number): string {
  return scroll === BOTTOM_SCROLL_REQUEST ? "bottom" : String(scroll);
}
