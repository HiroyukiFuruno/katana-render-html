import type { JsonValue } from "./dynamic-state";
import { ImageComparisonSession } from "./image-comparison-session";
import { sha256File } from "./reference-capture";
import { assertStage90Manifest } from "./stage-score";
import { assertStrictEvidence } from "./stage-score-evidence";
import {
  assertReportedScore,
  strictArray,
  strictPath,
  strictRecord,
  strictText,
} from "./stage-score-provenance";
import { STAGE90_THRESHOLD, type StageViewport } from "./stage-score-types";
import { positiveNumber, record } from "./stage-score-values";

/** Strict evidence-bound stage gate. Unlike the diagnostic loader, this recomputes PNG scores. */
export function assertStrictStage90Manifest(
  value: JsonValue,
  trustedValue: JsonValue,
  comparisonSession = new ImageComparisonSession(),
): void {
  assertStage90Manifest(value, trustedValue);
  const manifest = strictRecord(value, "stage manifest");
  const trusted = strictRecord(trustedValue, "trusted stage expectation");
  if (manifest.profile !== "stage90" || manifest.threshold !== STAGE90_THRESHOLD)
    throw new Error("strict stage profile or threshold differs");
  if (
    manifest.sourceSha256 !== trusted.sourceSha256 ||
    manifest.binarySha256 !== trusted.binarySha256
  )
    throw new Error("strict stage provenance differs");
  const actualImages = strictArray(manifest.images, "stage images");
  const trustedImages = strictArray(trusted.images, "trusted images");
  const expected = new Map(trustedImages.map((image) => [strictText(image.key, "key"), image]));
  if (expected.size !== trustedImages.length || actualImages.length !== expected.size)
    throw new Error("strict stage image coverage is incomplete or duplicated");
  const seen = new Set<string>();
  for (const image of actualImages) {
    const key = strictText(image.key, "image key");
    if (seen.has(key)) throw new Error(`duplicate strict stage image: ${key}`);
    seen.add(key);
    const expectation = expected.get(key);
    if (!expectation) throw new Error(`unexpected strict stage image: ${key}`);
    assertStrictImage(
      image,
      expectation,
      strictText(trusted.binarySha256, "binary SHA"),
      comparisonSession,
    );
  }
  if (seen.size !== expected.size) throw new Error("missing strict stage image");
}

function assertStrictImage(
  image: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  binarySha256: string,
  comparisonSession: ImageComparisonSession,
): void {
  const referencePath = strictPath(expectation.referencePath, "reference PNG");
  const candidatePath = strictPath(image.candidatePath, "candidate PNG");
  const evidencePath = strictPath(image.operationEvidencePath, "operation evidence");
  const candidateSha = assertStrictPng(
    image,
    expectation,
    referencePath,
    candidatePath,
    binarySha256,
    comparisonSession,
  );
  assertStrictEvidence(image, expectation, evidencePath, candidateSha, binarySha256);
}

function assertStrictPng(
  image: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  referencePath: string,
  candidatePath: string,
  binarySha256: string,
  comparisonSession: ImageComparisonSession,
): string {
  const referenceSha = sha256File(referencePath);
  const candidateSha = sha256File(candidatePath);
  if (referenceSha !== strictText(expectation.referenceSha256, "reference SHA"))
    throw new Error(`reference PNG changed: ${strictText(image.key, "image key")}`);
  if (candidateSha !== strictText(image.candidateSha256, "candidate SHA"))
    throw new Error(`candidate PNG SHA differs: ${strictText(image.key, "image key")}`);
  if (candidateSha !== strictText(expectation.candidateSha256, "expected candidate SHA"))
    throw new Error(
      `candidate PNG is not the trusted image: ${strictText(image.key, "image key")}`,
    );
  if (
    strictText(image.sourceSha256, "image source SHA") !==
      strictText(expectation.sourceSha256, "expected source SHA") ||
    strictText(image.binarySha256, "image binary SHA") !== binarySha256
  )
    throw new Error(`strict image provenance differs: ${strictText(image.key, "image key")}`);
  assertStrictImageDimensions(image, expectation, referencePath, candidatePath);
  const score = comparisonSession.compare(referencePath, candidatePath, STAGE90_THRESHOLD);
  if (score.rmseScore < STAGE90_THRESHOLD || score.maeScore < STAGE90_THRESHOLD)
    throw new Error(`strict stage score below 90: ${strictText(image.key, "image key")}`);
  assertReportedScore(image, score.rmseScore, score.maeScore);
  return candidateSha;
}

function assertStrictImageDimensions(
  image: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  referencePath: string,
  candidatePath: string,
): void {
  const expectedViewport = strictViewport(expectation.viewport, "trusted viewport");
  const actualViewport = strictViewport(image.viewport, "image viewport");
  if (
    actualViewport.width !== expectedViewport.width ||
    actualViewport.height !== expectedViewport.height ||
    actualViewport.scale !== expectedViewport.scale
  )
    throw new Error(`image viewport differs: ${strictText(image.key, "image key")}`);
  const expectedWidth = expectedViewport.width * expectedViewport.scale;
  const expectedHeight = expectedViewport.height * expectedViewport.scale;
  if (!Number.isInteger(expectedWidth) || !Number.isInteger(expectedHeight))
    throw new Error(
      `viewport pixel dimensions are not integral: ${strictText(image.key, "image key")}`,
    );
  for (const [label, pathname] of [
    ["reference", referencePath],
    ["candidate", candidatePath],
  ] as const) {
    const dimensions = pngDimensions(pathname);
    if (dimensions.width !== expectedWidth || dimensions.height !== expectedHeight)
      throw new Error(
        `${label} PNG dimensions differ from viewport: ${strictText(image.key, "image key")}`,
      );
  }
}

function strictViewport(value: JsonValue | undefined, name: string): StageViewport {
  if (!record(value)) throw new Error(`invalid ${name}`);
  return {
    width: positiveNumber(value.width, `${name} width`),
    height: positiveNumber(value.height, `${name} height`),
    scale: positiveNumber(value.scale, `${name} scale`),
  };
}

function pngDimensions(pathname: string): { width: number; height: number } {
  const result = Bun.spawnSync(["magick", "identify", "-format", "%w %h", pathname]);
  if (result.exitCode !== 0) throw new Error(`PNG dimensions unavailable: ${pathname}`);
  const values = new TextDecoder().decode(result.stdout).trim().split(/\s+/).map(Number);
  const width = values.at(0);
  const height = values.at(1);
  if (
    width === undefined ||
    height === undefined ||
    !Number.isInteger(width) ||
    !Number.isInteger(height)
  )
    throw new Error(`invalid PNG dimensions: ${pathname}`);
  return { width, height };
}
