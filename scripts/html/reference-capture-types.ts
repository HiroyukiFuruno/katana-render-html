export type CaptureMode = "viewport" | "full-page" | "scroll";
export type ImageFailurePolicy = "complete" | "natural-width";

export interface CaptureOptions {
  htmlPath: string;
  krrPath: string;
  outputDir: string;
  width: number;
  height: number;
  scale: number;
  mode: CaptureMode;
  scrollY: number;
  minScore: number;
  expectedHtmlSha256?: string;
}

export interface ImageSize {
  width: number;
  height: number;
}

export interface ScoreReport {
  score: number;
  rmseScore: number;
  maeScore: number;
  minScore: number;
  passed: boolean;
  dimensions: ImageSize;
}

export interface BrowserMetadata {
  name: string;
  version: string;
  actualScrollY: number;
}
