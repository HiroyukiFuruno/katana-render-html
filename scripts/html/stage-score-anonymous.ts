import type { JsonValue } from "./dynamic-state";
import { canonicalSourceSha } from "./stage-score-artifacts";
import { readCanonicalManifest } from "./stage-score-canonical";
import {
  anonymousImages,
  assertCanonicalScrollPlan,
  collectAnonymousResultFailures,
  extractSidebarTargets,
  missingAnonymousPerformance,
} from "./stage-score-failures";
import {
  type AnonymousFidelityFailure,
  STAGE90_THRESHOLD,
  type StageViewport,
  type TrustedImageExpectation,
  type TrustedPerformance,
  type TrustedStage90Expectations,
} from "./stage-score-types";
import { record, sha, viewportKey } from "./stage-score-values";

export interface AnonymousDocumentExpectations {
  profile: "stage90-anonymous-document";
  sourceSha256: string;
  binarySha256: string;
  images: TrustedImageExpectation[];
  viewports: Array<{
    viewport: StageViewport;
    maxScrollY: number;
    scrollKeys: string[];
    tocKeys: string[];
  }>;
  performance?: TrustedPerformance;
}

export async function loadAnonymousDocumentExpectations(
  scrollManifestPaths: string[],
  binarySha256: string,
): Promise<AnonymousDocumentExpectations> {
  const required = new Set(["1280x900@1", "960x720@1", "620x900@1"]);
  if (scrollManifestPaths.length !== required.size)
    throw new Error("anonymous document requires three viewport manifests");
  const reports = scrollManifestPaths.map(readCanonicalManifest);
  const seen = new Set(reports.map((report) => viewportKey(report.viewport)));
  if (seen.size !== required.size || [...required].some((key) => !seen.has(key)))
    throw new Error("anonymous document viewport set is incomplete");
  const sourceSha256 = canonicalSourceSha(reports, []);
  const tocTargets = await extractSidebarTargets(reports[0]?.htmlPath ?? "");
  const firstEntries = reports[0]?.entries ?? [];
  if (firstEntries.length !== tocTargets.size)
    throw new Error(
      `anonymous document TOC coverage is incomplete: ${firstEntries.length}/${tocTargets.size}`,
    );
  const tocKeys = new Set(firstEntries.map((entry) => `${entry.destination}:${entry.hash}`));
  if (tocKeys.size !== tocTargets.size || [...tocTargets].some((target) => !tocKeys.has(target)))
    throw new Error("anonymous document TOC entries differ from DOM");
  const viewports = reports.map((report) => {
    const entries = report.entries ?? [];
    if (
      entries.length !== tocTargets.size ||
      new Set(entries.map((entry) => `${entry.destination}:${entry.hash}`)).size !== tocTargets.size
    )
      throw new Error("anonymous document TOC coverage differs");
    if (entries.some((entry) => !tocKeys.has(`${entry.destination}:${entry.hash}`)))
      throw new Error("anonymous document TOC destination differs");
    if (!report.scrolls || report.scrolls.length === 0)
      throw new Error("anonymous document scroll coverage is empty");
    assertCanonicalScrollPlan(report);
    return {
      viewport: report.viewport,
      maxScrollY: report.maxScrollY,
      scrollKeys: report.scrolls.map((scroll) => scroll.name),
      tocKeys: entries.map((entry) => entry.destination),
    };
  });
  return {
    profile: "stage90-anonymous-document",
    sourceSha256,
    binarySha256: sha(binarySha256, "binary SHA"),
    images: reports.flatMap((report) => anonymousImages(report, sourceSha256)),
    viewports,
  };
}

export function anonymousExpectationsAsTrusted(
  expectations: AnonymousDocumentExpectations,
): TrustedStage90Expectations {
  return {
    profile: "stage90",
    threshold: STAGE90_THRESHOLD,
    sourceSha256: expectations.sourceSha256,
    binarySha256: expectations.binarySha256,
    images: expectations.images,
    tocKeys: expectations.images.filter((image) => image.kind === "toc").map((image) => image.key),
    performance: expectations.performance ?? missingAnonymousPerformance(),
  };
}

export function assertAnonymousFidelityResults(
  resultsValue: JsonValue,
  expectations: AnonymousDocumentExpectations,
): void {
  const failures = collectAnonymousFidelityFailures(resultsValue, expectations);
  if (failures.length > 0)
    throw new Error(
      `anonymous fidelity rejected:\n${failures.map((failure) => failure.message).join("\n")}`,
    );
}

export function collectAnonymousFidelityFailures(
  resultsValue: JsonValue,
  expectations: AnonymousDocumentExpectations,
): AnonymousFidelityFailure[] {
  const failures: AnonymousFidelityFailure[] = [];
  if (!record(resultsValue) || !Array.isArray(resultsValue.results)) {
    return [{ kind: "inventory", key: "results", message: "invalid anonymous fidelity results" }];
  }
  if (resultsValue.htmlSha256 !== expectations.sourceSha256)
    failures.push({
      kind: "provenance",
      key: "htmlSha256",
      message: "anonymous source SHA differs",
    });
  if (resultsValue.binarySha256 !== expectations.binarySha256)
    failures.push({
      kind: "provenance",
      key: "binarySha256",
      message: "anonymous binary SHA differs",
    });

  const expected = expectations.images.filter((image) => image.kind === "scroll");
  const seen = new Set<string>();
  if (resultsValue.results.length !== expected.length)
    failures.push({
      kind: "inventory",
      key: "results",
      message: `anonymous fidelity scroll results incomplete: ${resultsValue.results.length}/${expected.length}`,
    });
  for (const result of resultsValue.results)
    failures.push(...collectAnonymousResultFailures(result, expected, seen));
  for (const image of expected)
    if (!seen.has(image.key))
      failures.push({
        kind: "inventory",
        key: image.key,
        message: `missing anonymous result: ${image.key}`,
      });
  return failures;
}
