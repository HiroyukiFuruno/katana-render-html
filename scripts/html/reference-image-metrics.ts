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

function parseImageSize(output: string, pathname: string): ImageSize {
  const dimensions = output.trim().split(/\s+/).map(Number);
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

function identifyPair(left: string, right: string): [ImageSize, ImageSize] {
  const result = spawnSync("magick", ["identify", "-format", "%w %h\n", left, right]);
  if (result.status !== 0) throw new Error(`ImageMagick identify failed for ${left} or ${right}`);
  const rows = new TextDecoder()
    .decode(result.stdout ?? new Uint8Array())
    .trim()
    .split("\n");
  const [first, second] = rows;
  if (rows.length === 2 && first !== undefined && second !== undefined) {
    return [parseImageSize(first, left), parseImageSize(second, right)];
  }
  const identify = (pathname: string): ImageSize => {
    const single = spawnSync("magick", ["identify", "-format", "%w %h", pathname]);
    if (single.status !== 0) throw new Error(`ImageMagick identify failed for ${pathname}`);
    return parseImageSize(new TextDecoder().decode(single.stdout ?? new Uint8Array()), pathname);
  };
  return [identify(left), identify(right)];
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

function compareImagePair(
  left: string,
  right: string,
): { sizes: [ImageSize, ImageSize]; errors: [number, number] } | undefined {
  const args = [left, right, "-format", "%w %h\n", "-write", "info:"];
  for (const metric of ["RMSE", "MAE"]) {
    args.push(
      "(",
      "-clone",
      "0,1",
      "-metric",
      metric,
      "-compare",
      "-format",
      "%[distortion]\n",
      "-write",
      "info:",
      "+delete",
      ")",
    );
  }
  const result = spawnSync("magick", [...args, "null:"]);
  if (result.status !== 0 || result.stderr.length !== 0) return undefined;
  const rows = result.stdout.toString("utf8").trim().split(/\r?\n/);
  const [leftSize, rightSize, rmse, mae] = rows;
  // 複数フレームや想定外の出力は、個別比較の既存手順で判定する。
  if (
    rows.length !== 4 ||
    leftSize === undefined ||
    rightSize === undefined ||
    !/^\d+ \d+$/.test(leftSize) ||
    !/^\d+ \d+$/.test(rightSize) ||
    !rmse ||
    !mae
  )
    return undefined;
  const rmseError = Number(rmse);
  const maeError = Number(mae);
  if (!Number.isFinite(rmseError) || !Number.isFinite(maeError)) return undefined;
  return {
    sizes: [parseImageSize(leftSize, left), parseImageSize(rightSize, right)],
    errors: [rmseError, maeError],
  };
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
  const comparison = compareImagePair(chromePath, krrPath);
  const [capturedSize, krrSize] = comparison?.sizes ?? identifyPair(chromePath, krrPath);
  if (capturedSize.width !== krrSize.width || capturedSize.height !== krrSize.height) {
    throw new Error(
      `PNG dimensions differ: Chrome ${capturedSize.width}x${capturedSize.height}, KRR ${krrSize.width}x${krrSize.height}`,
    );
  }
  const [rmseError, maeError] = comparison?.errors ?? [
    compare("RMSE", chromePath, krrPath),
    compare("MAE", chromePath, krrPath),
  ];
  const report = scoreFromErrors(rmseError, maeError, minScore);
  report.dimensions = capturedSize;
  return report;
}
