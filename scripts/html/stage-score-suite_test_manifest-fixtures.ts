import fs from "node:fs";
import path from "node:path";
import type { CatalogCase } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import type { requiredStageScoreTuples } from "./stage-score-suite";
import type { JsonObject, Viewport } from "./stage-score-suite_test_types";

interface ManifestInput {
  entry: CatalogCase;
  viewport: Viewport;
  state: string;
  actualScrollY: number;
  temporary: string;
  sourceSha: string;
  binarySha: string;
  nonce: string;
  pngSha: string;
  png: string;
  index: number;
  operation: ReturnType<typeof requiredStageScoreTuples>[number];
}
export function conditionManifest({
  entry,
  viewport,
  state,
  actualScrollY,
  temporary,
  sourceSha,
  binarySha,
  nonce,
  pngSha,
  png,
  index,
  operation,
}: ManifestInput): JsonObject {
  const key = `${entry.id}/${viewport.width}x${viewport.height}@${viewport.scale}/${state}/scroll/${actualScrollY}`;
  const evidencePath = path.join(
    temporary,
    `${entry.id}-${viewport.width}x${viewport.height}-${state}.json`,
  );
  const evidence: JsonObject = {
    status: "matched",
    sourceSha256: sourceSha,
    binarySha256: binarySha,
    caseId: entry.id,
    state,
    actualScrollY,
    maxScrollY: Math.max(actualScrollY, 0),
    targetVisible: true,
    nonce,
    candidateSha256: pngSha,
    key,
    kind: "scroll",
    viewport,
    requestedY: actualScrollY,
    observedHash: "#target",
  };
  fs.writeFileSync(evidencePath, JSON.stringify(evidence));
  const image: JsonObject = {
    key,
    caseId: entry.id,
    state,
    kind: "scroll",
    actualScrollY,
    maxScrollY: Math.max(actualScrollY, 0),
    requestedY: actualScrollY,
    viewportHeight: viewport.height,
    viewport,
    sourceSha256: sourceSha,
    binarySha256: binarySha,
    targetVisible: true,
    nonce,
    observedHash: "#target",
    referencePath: png,
    referenceSha256: pngSha,
    candidatePath: png,
    candidateSha256: pngSha,
    rmseScore: 100,
    maeScore: 100,
    operationEvidencePath: evidencePath,
    operationEvidenceSha256: sha256File(evidencePath),
    operationState: "matched",
    evidenceId: `evidence-${index}`,
  };
  const images = [image];
  if (actualScrollY > 0) {
    const topKey = `${entry.id}/${viewport.width}x${viewport.height}@${viewport.scale}/${state}/scroll/0`;
    const topEvidencePath = path.join(temporary, `${entry.id}-${index}-scroll-top.json`);
    fs.writeFileSync(
      topEvidencePath,
      JSON.stringify({
        ...evidence,
        actualScrollY: 0,
        requestedY: 0,
        key: topKey,
        candidateSha256: pngSha,
      }),
    );
    images.unshift({
      ...image,
      key: topKey,
      actualScrollY: 0,
      requestedY: 0,
      operationEvidencePath: topEvidencePath,
      operationEvidenceSha256: sha256File(topEvidencePath),
      evidenceId: `evidence-${index}-scroll-top`,
    });
  }
  const performance: JsonObject = {
    environment: "test",
    conditionId: operation.conditionId,
    phases: ["cold", "warm", "re-display", "full-Y", "post-operation"].map((name) => ({
      name,
      observedMs: 1,
      baselineMs: 1,
      observedMemoryBytes: 1,
      baselineMemoryBytes: 1,
      measurementPairs: 1,
    })),
  };
  const manifest: JsonObject = {
    profile: "stage90",
    threshold: 90,
    sourceSha256: sourceSha,
    binarySha256: binarySha,
    images,
    tocKeys: [],
    performance,
  };
  return manifest;
}
