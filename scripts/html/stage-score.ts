import type { JsonValue } from "./dynamic-state";
import { parseStage90, parseTrusted } from "./stage-score-parse";
import {
  REQUIRED_PHASES,
  STAGE90_THRESHOLD,
  type Stage90Manifest,
  type StageImageResult,
  type TrustedImageExpectation,
  type TrustedPerformance,
  type TrustedStage90Expectations,
} from "./stage-score-types";
import { positive, viewportKey } from "./stage-score-values";

export {
  type AnonymousDocumentExpectations,
  anonymousExpectationsAsTrusted,
  assertAnonymousFidelityResults,
  collectAnonymousFidelityFailures,
  loadAnonymousDocumentExpectations,
} from "./stage-score-anonymous";
export { loadCanonicalTrustedExpectations } from "./stage-score-canonical";
export { assertStrictHtml84ChromeReceipt, ChromeEvidenceValidation } from "./stage-score-chrome";
export { extractSidebarTargets } from "./stage-score-failures";
export { assertStrictHtml84KrrReceipt } from "./stage-score-krr";
export { assertOnlyStrictKeys } from "./stage-score-provenance";
export { assertStrictStage90Manifest } from "./stage-score-strict";
export {
  type AnonymousFidelityFailure,
  type Html84ConditionIdentity,
  type PerformancePhase,
  STAGE90_THRESHOLD,
  type Stage90Manifest,
  type StageImageKind,
  type StageImageResult,
  type StageViewport,
  type TrustedImageExpectation,
  type TrustedPerformance,
  type TrustedStage90Expectations,
} from "./stage-score-types";

export function assertStage90Manifest(value: JsonValue, trustedValue: JsonValue): void {
  const manifest = parseStage90(value);
  const trusted = parseTrusted(trustedValue);
  assertIdentity(manifest, trusted);
  assertImages(manifest.images, trusted);
  assertScrollGroups(manifest.images, trusted.images);
  assertPerformance(manifest.performance, trusted.performance);
}

function assertIdentity(manifest: Stage90Manifest, trusted: TrustedStage90Expectations): void {
  if (
    manifest.sourceSha256 !== trusted.sourceSha256 ||
    manifest.binarySha256 !== trusted.binarySha256
  )
    throw new Error("stage provenance differs from trusted expectation");
}

function assertImages(images: StageImageResult[], trusted: TrustedStage90Expectations): void {
  const expected = new Map(trusted.images.map((image) => [image.key, image]));
  const actual = new Set(images.map((image) => image.key));
  if (expected.size === 0 || expected.size !== trusted.images.length)
    throw new Error("trusted image coverage is empty or duplicated");
  if (actual.size !== images.length || actual.size !== expected.size)
    throw new Error("stage90 image coverage is incomplete or duplicated");
  for (const image of images) {
    const reference = expected.get(image.key);
    if (!reference) throw new Error(`unexpected stage90 image: ${image.key}`);
    compareImageContract(image, reference, trusted.binarySha256);
  }
  const toc = new Set(trusted.tocKeys);
  if (toc.size !== trusted.tocKeys.length) throw new Error("duplicate trusted TOC key");
  for (const key of toc) {
    const image = images.find((entry) => entry.key === key);
    if (image?.kind !== "toc" || !image.targetVisible) throw new Error(`missing TOC image: ${key}`);
  }
}

function compareImageContract(
  image: StageImageResult,
  expected: TrustedImageExpectation,
  binarySha: string,
): void {
  if (
    image.caseId !== expected.caseId ||
    image.state !== expected.state ||
    image.kind !== expected.kind ||
    image.viewport.width !== expected.viewport.width ||
    image.viewport.height !== expected.viewport.height ||
    image.viewport.scale !== expected.viewport.scale ||
    image.actualScrollY !== expected.actualScrollY ||
    image.maxScrollY !== expected.maxScrollY ||
    image.viewportHeight !== expected.viewportHeight
  )
    throw new Error(`stage image contract differs: ${image.key}`);
  if (image.actualScrollY < 0 || image.actualScrollY > image.maxScrollY)
    throw new Error(`invalid scroll position: ${image.key}`);
  if (
    image.rmseScore < STAGE90_THRESHOLD ||
    image.maeScore < STAGE90_THRESHOLD ||
    image.rmseScore > 100 ||
    image.maeScore > 100
  )
    throw new Error(`stage90 image score invalid: ${image.key}`);
  if (!image.targetVisible || image.operationState !== "matched")
    throw new Error(`stage operation state is not matched: ${image.key}`);
  if (
    image.sourceSha256 !== expected.sourceSha256 ||
    image.referenceSha256 !== expected.referenceSha256 ||
    image.binarySha256 !== binarySha
  )
    throw new Error(`stage90 provenance differs: ${image.key}`);
}

function assertScrollGroups(images: StageImageResult[], expected: TrustedImageExpectation[]): void {
  const groups = new Map<string, StageImageResult[]>();
  for (const image of images.filter((entry) => entry.kind === "scroll")) {
    const key = `${image.caseId}/${viewportKey(image.viewport)}/${image.state}`;
    const group = groups.get(key) ?? [];
    group.push(image);
    groups.set(key, group);
  }
  const expectedGroups = new Set(
    expected
      .filter((entry) => entry.kind === "scroll")
      .map((entry) => `${entry.caseId}/${viewportKey(entry.viewport)}/${entry.state}`),
  );
  if (groups.size !== expectedGroups.size)
    throw new Error("scroll case/viewport/state coverage is incomplete");
  for (const group of groups.values()) assertOneScrollGroup(group);
}

function assertOneScrollGroup(group: StageImageResult[]): void {
  const sorted = [...group].sort((left, right) => left.actualScrollY - right.actualScrollY);
  let end = 0;
  for (const image of sorted) {
    if (image.actualScrollY > end + 0.01) throw new Error(`scroll coverage gap: ${image.key}`);
    end = Math.max(end, image.actualScrollY + image.viewportHeight);
  }
  const bottom = sorted.at(-1);
  if (!bottom || bottom.actualScrollY < bottom.maxScrollY - 0.01)
    throw new Error("bottom scroll coverage is missing");
}

function assertPerformance(
  actual: Stage90Manifest["performance"],
  trusted: TrustedPerformance,
): void {
  if (actual.environment !== trusted.environment || actual.conditionId !== trusted.conditionId)
    throw new Error("performance measurement conditions differ");
  if (
    actual.phases.length !== REQUIRED_PHASES.length ||
    new Set(actual.phases.map((phase) => phase.name)).size !== actual.phases.length
  )
    throw new Error("performance phases incomplete or duplicated");
  for (const name of REQUIRED_PHASES) {
    const phase = actual.phases.find((item) => item.name === name);
    const expected = trusted.phases.find((item) => item.name === name);
    if (
      !phase ||
      !expected ||
      !Number.isInteger(phase.measurementPairs) ||
      phase.measurementPairs < 1
    )
      throw new Error(`performance phase missing: ${name}`);
    if (
      phase.baselineMs !== expected.baselineMs ||
      phase.baselineMemoryBytes !== expected.baselineMemoryBytes ||
      phase.observedMs !== expected.observedMs ||
      phase.observedMemoryBytes !== expected.observedMemoryBytes ||
      phase.measurementPairs !== expected.measurementPairs
    )
      throw new Error(`performance differs from measured evidence: ${name}`);
    if (
      !positive(phase.observedMs) ||
      !positive(phase.baselineMs) ||
      !positive(phase.observedMemoryBytes) ||
      !positive(phase.baselineMemoryBytes) ||
      phase.observedMs > phase.baselineMs ||
      phase.observedMemoryBytes > phase.baselineMemoryBytes
    )
      throw new Error(`performance regressed: ${name}`);
  }
}
