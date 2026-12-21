export const BOTTOM_SCROLL_REQUEST = 1_000_000_000;
export const TOC_LINK_SELECTOR = '.sidebar .toc-item[href^="#"], nav a[href^="#"]';

export interface ScrollViewport {
  width: number;
  height: number;
}

export interface ScrollRequest {
  name: string;
  requested: number;
}

export interface TocEvidence {
  index: number;
  href: string;
  text: string;
  targetId: string | null;
  targetExists: boolean;
  hash: string;
  requestedScrollY: number;
  actualScrollY: number;
  targetTop: number | null;
  targetVisible: boolean;
  capturePath: string;
  viewport: ScrollViewport;
}

export interface ScrollCoverageManifest {
  htmlPath: string;
  htmlSha256: string;
  viewport: ScrollViewport & { scale: 1 };
  scrollHeight: number;
  maxScrollY: number;
  scrolls: Array<ScrollRequest & { actual: number; capturePath: string }>;
  toc: TocEvidence[];
  entries: Array<{
    destination: string;
    hash: string;
    scrollY: number;
    capturePath: string;
    targetVisible: boolean;
  }>;
  coverage: { positions: number[]; gapLimit: number };
}

export interface MeasureScrollCoverageInput {
  htmlPath: string;
  viewport: ScrollViewport;
  outputDir: string;
}

function finite(value: number, label: string): number {
  if (!Number.isFinite(value) || value < 0)
    throw new Error(`${label} must be finite and non-negative`);
  return value;
}

/** Build overlapping viewport samples, preserving the legacy 600/1800 points and TOC targets. */
export function buildScrollPlan(
  maxScrollY: number,
  viewportHeight: number,
  targetScrollYs: number[] = [],
): ScrollRequest[] {
  const max = finite(maxScrollY, "maxScrollY");
  const height = finite(viewportHeight, "viewportHeight");
  if (height === 0) throw new Error("viewportHeight must be greater than zero");
  const clamp = (position: number): number => Math.round(Math.min(max, Math.max(0, position)));
  const positions = new Set<number>([0, clamp(600), clamp(1800)]);
  const step = height * 0.8;
  for (let position = 0; position <= max; position += step) positions.add(clamp(position));
  for (const target of targetScrollYs) positions.add(clamp(finite(target, "targetScrollY")));
  const ordered = [...positions].sort((left, right) => left - right);
  return [
    ...ordered.map((requested) => ({ name: String(requested), requested })),
    { name: "bottom", requested: BOTTOM_SCROLL_REQUEST },
  ];
}

/** Assert that every part of the document can be seen by at least one captured viewport. */
export function assertScrollCoverage(
  actualScrollYs: number[],
  maxScrollY: number,
  viewportHeight: number,
): void {
  const max = finite(maxScrollY, "maxScrollY");
  const height = finite(viewportHeight, "viewportHeight");
  if (height === 0) throw new Error("viewportHeight must be greater than zero");
  if (
    actualScrollYs.some(
      (position) => !Number.isFinite(position) || position < -0.01 || position > max + 0.01,
    )
  ) {
    throw new Error("scroll coverage contains an invalid position");
  }
  const positions = actualScrollYs.slice().sort((left, right) => left - right);
  if (positions.length === 0 || (positions[0] ?? Infinity) > 0.01) {
    throw new Error("scroll coverage does not start at document top");
  }
  const gapLimit = height * 0.8 + 0.01;
  for (let index = 1; index < positions.length; index += 1) {
    const previous = positions[index - 1] ?? 0;
    const current = positions[index] ?? previous;
    if (current - previous > gapLimit)
      throw new Error(`scroll coverage gap: ${previous}..${current}`);
  }
  const last = positions.at(-1) ?? 0;
  if (max - last > 0.01)
    throw new Error(`scroll coverage does not reach document bottom: ${last} < ${max}`);
}
