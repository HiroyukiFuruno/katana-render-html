import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { resolveArtifact } from "./stage-score-artifacts";
import {
  type AnonymousFidelityFailure,
  type CanonicalReport,
  STAGE90_THRESHOLD,
  type TrustedImageExpectation,
  type TrustedPerformance,
} from "./stage-score-types";
import { record, viewportKey } from "./stage-score-values";

export function collectAnonymousResultFailures(
  result: JsonValue,
  expected: TrustedImageExpectation[],
  seen: Set<string>,
): AnonymousFidelityFailure[] {
  if (!record(result) || !record(result.viewport) || !record(result.score))
    return [
      { kind: "inventory", key: "invalid-result", message: "invalid anonymous fidelity result" },
    ];
  const viewportValue = result.viewport;
  if (!record(viewportValue))
    return [
      { kind: "inventory", key: "invalid-viewport", message: "invalid anonymous result viewport" },
    ];
  const viewport = viewportValue;
  const actualY = typeof result.chromeScrollY === "number" ? result.chromeScrollY : Number.NaN;
  const requested = typeof result.requested === "number" ? result.requested : Number.NaN;
  const name =
    requested === 1e9
      ? "bottom"
      : Number.isFinite(requested)
        ? String(requested)
        : "invalid-request";
  const image = expected.find(
    (entry) =>
      entry.viewport.width === viewport.width &&
      entry.viewport.height === viewport.height &&
      entry.key.endsWith(`/scroll/${name}`),
  );
  const key = image?.key ?? `${viewport.width}x${viewport.height}/scroll/${name}`;
  if (!image || image.actualScrollY !== actualY)
    return [{ kind: "inventory", key, message: `anonymous result has no canonical image: ${key}` }];
  return collectAnonymousImageFailures(result, image, actualY, seen);
}

export function missingAnonymousPerformance(): TrustedPerformance {
  throw new Error("anonymous expectations have no measured performance evidence");
}

function collectAnonymousImageFailures(
  result: { [key: string]: JsonValue },
  image: TrustedImageExpectation,
  actualY: number,
  seen: Set<string>,
): AnonymousFidelityFailure[] {
  const failures: AnonymousFidelityFailure[] = [];
  if (seen.has(image.key))
    failures.push({
      kind: "inventory",
      key: image.key,
      message: `duplicate anonymous result: ${image.key}`,
    });
  seen.add(image.key);
  if (result.referenceSha256 !== image.referenceSha256)
    failures.push({
      kind: "reference",
      key: image.key,
      message: `anonymous reference differs: ${image.key}`,
    });
  const score =
    record(result.score) && typeof result.score.score === "number"
      ? result.score.score
      : Number.NaN;
  if (!Number.isFinite(score) || score < STAGE90_THRESHOLD)
    failures.push({
      kind: "score",
      key: image.key,
      message: `anonymous fidelity score below 90: ${image.key} (${score})`,
    });
  if (result.krrScrollY !== actualY)
    failures.push({
      kind: "scroll",
      key: image.key,
      message: `anonymous scroll mismatch: ${image.key} (Chrome ${actualY}, KRR ${String(result.krrScrollY)})`,
    });
  return failures;
}

export function anonymousImages(
  report: CanonicalReport,
  sourceSha256: string,
): TrustedImageExpectation[] {
  const viewportName = viewportKey(report.viewport);
  const prefix = `anonymous-document/${viewportName}/initial`;
  const scrollImages = (report.scrolls ?? []).map((scroll) => ({
    key: `${prefix}/scroll/${scroll.name}`,
    caseId: "anonymous-document",
    viewport: report.viewport,
    state: "initial",
    kind: "scroll" as const,
    actualScrollY: scroll.actual,
    maxScrollY: report.maxScrollY,
    viewportHeight: report.viewport.height,
    sourceSha256,
    referenceSha256: sha256File(resolveArtifact(scroll.capturePath)),
  }));
  const tocImages = (report.entries ?? []).map((entry) => ({
    key: `${prefix}/toc/${entry.destination}`,
    caseId: "anonymous-document",
    viewport: report.viewport,
    state: "initial",
    kind: "toc" as const,
    actualScrollY: entry.scrollY,
    maxScrollY: report.maxScrollY,
    viewportHeight: report.viewport.height,
    sourceSha256,
    referenceSha256: sha256File(resolveArtifact(entry.capturePath)),
  }));
  return [...scrollImages, ...tocImages];
}

export async function extractSidebarTargets(htmlPath: string): Promise<Set<string>> {
  const html = fs.readFileSync(path.resolve(htmlPath), "utf8");
  const targets = new Set<string>();
  await new HTMLRewriter()
    .on("nav.sidebar a.toc-item", {
      element(element) {
        const hash = element.getAttribute("href");
        if (hash?.startsWith("#") && hash.length > 1) targets.add(`${hash.slice(1)}:${hash}`);
      },
    })
    .transform(new Response(html))
    .text();
  if (targets.size === 0) throw new Error("anonymous document sidebar TOC is empty");
  return targets;
}

export function assertCanonicalScrollPlan(report: CanonicalReport): void {
  const positions = (report.scrolls ?? [])
    .map((scroll) => scroll.actual)
    .sort((left, right) => left - right);
  if (
    positions[0] !== 0 ||
    positions.at(-1) !== report.maxScrollY ||
    report.scrolls?.at(-1)?.name !== "bottom"
  )
    throw new Error("anonymous document scroll plan lacks top or bottom");
  const gapLimit = report.viewport.height * 0.8 + 0.01;
  for (let index = 1; index < positions.length; index += 1)
    if ((positions[index] ?? 0) - (positions[index - 1] ?? 0) > gapLimit)
      throw new Error("anonymous document scroll coverage gap");
}
