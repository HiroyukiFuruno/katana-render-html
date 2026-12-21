import { spawnSync } from "node:child_process";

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

export function parseMetricOutput(value: string): number {
  const match = value.match(/\(([-+]?\d*\.?\d+(?:e[-+]?\d+)?)\)/i);
  if (!match?.[1]) throw new Error(`ImageMagick metric parse failed: ${value.trim()}`);
  const parsed = Number(match[1]);
  if (!Number.isFinite(parsed)) throw new Error(`Invalid image metric: ${value.trim()}`);
  return parsed;
}

export function scoreFromErrors(
  rmseError: number,
  maeError: number,
  minScore: number,
): ScoreReport {
  const rmseScore = Math.max(0, 100 * (1 - rmseError));
  const maeScore = Math.max(0, 100 * (1 - maeError));
  const score = Math.min(rmseScore, maeScore);
  return {
    score,
    rmseScore,
    maeScore,
    minScore,
    passed: score >= minScore,
    dimensions: { width: 0, height: 0 },
  };
}

function identify(pathname: string): ImageSize {
  const result = spawnSync("magick", ["identify", "-format", "%w %h", pathname]);
  if (result.status !== 0) throw new Error(`ImageMagick identify failed for ${pathname}`);
  const dimensions = new TextDecoder()
    .decode(result.stdout ?? new Uint8Array())
    .trim()
    .split(/\s+/)
    .map(Number);
  const width = dimensions.at(0);
  const height = dimensions.at(1);
  if (
    width === undefined ||
    height === undefined ||
    !Number.isFinite(width) ||
    !Number.isFinite(height)
  ) {
    throw new Error(`Invalid image dimensions for ${pathname}`);
  }
  return { width, height };
}

function compare(metric: string, left: string, right: string): number {
  const result = spawnSync("magick", ["compare", "-metric", metric, left, right, "null:"]);
  if (result.status !== 0 && result.status !== 1) {
    throw new Error(
      `ImageMagick compare failed (${metric}): ${new TextDecoder().decode(
        result.stderr ?? new Uint8Array(),
      )}`,
    );
  }
  return parseMetricOutput(
    `${new TextDecoder().decode(result.stderr ?? new Uint8Array())}${new TextDecoder().decode(
      result.stdout ?? new Uint8Array(),
    )}`,
  );
}

export function writeDiff(left: string, right: string, output: string): void {
  const result = spawnSync("magick", ["compare", "-compose", "difference", left, right, output]);
  if (result.status !== 0 && result.status !== 1) {
    throw new Error(
      `ImageMagick diff failed: ${new TextDecoder().decode(result.stderr ?? new Uint8Array())}`,
    );
  }
}

export function compareImages(chromePath: string, krrPath: string, minScore: number): ScoreReport {
  const capturedSize = identify(chromePath);
  const krrSize = identify(krrPath);
  if (capturedSize.width !== krrSize.width || capturedSize.height !== krrSize.height) {
    throw new Error(
      `PNG dimensions differ: Chrome ${capturedSize.width}x${capturedSize.height}, KRR ${krrSize.width}x${krrSize.height}`,
    );
  }
  const rmseError = compare("RMSE", chromePath, krrPath);
  const maeError = compare("MAE", chromePath, krrPath);
  const report = scoreFromErrors(rmseError, maeError, minScore);
  report.dimensions = capturedSize;
  return report;
}
