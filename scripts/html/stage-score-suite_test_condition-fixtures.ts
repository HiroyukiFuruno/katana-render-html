import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { type CatalogCase, readExpectedState } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import type { requiredStageScoreTuples } from "./stage-score-suite";
import { conditionManifest } from "./stage-score-suite_test_manifest-fixtures";
import { operationFinalFrame, operationFixture } from "./stage-score-suite_test_operation-fixtures";
import { viewportPng } from "./stage-score-suite_test_png";
import {
  CORETEXT_FIXTURE_AXIS_DEFAULT,
  CORETEXT_FIXTURE_AXIS_ID,
  CORETEXT_FIXTURE_AXIS_MAXIMUM,
  CORETEXT_FIXTURE_AXIS_MINIMUM,
  type JsonObject,
  type Viewport,
} from "./stage-score-suite_test_types";

export function conditionFixture(
  entry: CatalogCase,
  state: string,
  viewport: Viewport,
  index: number,
  temporary: string,
  sourceRoot: string,
  binaryPath: string,
  binarySha: string,
  operations: ReturnType<typeof requiredStageScoreTuples>,
): { candidate: JsonObject; trusted: JsonObject } {
  const png = viewportPng(temporary, viewport);
  const pngSha = sha256File(png);
  const sourceSha = sha256File(path.resolve(sourceRoot, entry.fixture));
  const nonce = `00000000-0000-4000-8000-${index.toString(16).padStart(12, "0")}`;
  const operation = operations.find(
    (tuple) =>
      tuple.caseId === entry.id &&
      tuple.state === state &&
      tuple.viewport.width === viewport.width &&
      tuple.viewport.height === viewport.height &&
      tuple.viewport.scale === viewport.scale,
  );
  if (!operation) throw new Error(`missing test operation ${entry.id}/${state}`);
  const operationEvidence = operationFixture(
    operation.operationKind,
    operation.targetSelector,
    sourceSha,
    png,
    index,
    temporary,
    viewport.height,
  );
  const operationFrame = operationFinalFrame(operationEvidence);
  const actualScrollY = operationFrame.scrollY;
  const manifest = conditionManifest({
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
  });
  const rawPath = path.join(temporary, `raw-${index}.json`);
  const chromeReceiptPath = path.join(temporary, `chrome-${index}.json`);
  const sourceFile = path.resolve(sourceRoot, entry.fixture);
  const fontPath = path.join(temporary, "font-bytes.bin");
  const canonicalFontPath = fs.realpathSync(fontPath);
  const rawState: JsonValue =
    entry.mode === "script"
      ? readExpectedState(sourceFile, entry.expectedStateId)
      : { observed: state, value: index };
  const physicalProvenance = {
    resourceProvenance: {
      inventoryComplete: true,
      requests: [
        {
          url: `file://${sourceFile}`,
          bodyPath: sourceFile,
          bytesSha256: sourceSha,
          loaded: true,
        },
      ],
    },
    fontProvenance: [
      {
        scope: "capture",
        family: "fixture-face",
        source: "system-physical-fixture",
        filePath: canonicalFontPath,
        fileSha256: sha256File(fontPath),
        faceIndex: 0,
        selected: true,
        fileBytesVerified: true,
        coreTextDescriptor: {
          urlPath: canonicalFontPath,
          postScriptName: "Fixture-Regular",
          variationAxes: [
            {
              identifier: CORETEXT_FIXTURE_AXIS_ID,
              minimumValue: CORETEXT_FIXTURE_AXIS_MINIMUM,
              maximumValue: CORETEXT_FIXTURE_AXIS_MAXIMUM,
              defaultValue: CORETEXT_FIXTURE_AXIS_DEFAULT,
            },
          ],
          variationCoordinates: [
            { identifier: CORETEXT_FIXTURE_AXIS_ID, value: CORETEXT_FIXTURE_AXIS_DEFAULT },
          ],
        },
      },
    ],
  };
  const rawReport = {
    schema: "krr-html84-raw-condition-v1",
    status: "observed",
    conditionId: operation.conditionId,
    caseId: entry.id,
    boundaryState: state,
    operationKind: operation.operationKind,
    executionNonce: nonce,
    htmlSha256: sourceSha,
    binarySha256: binarySha,
    capturePath: png,
    captureSha256: pngSha,
    viewport,
    state: rawState,
    geometry: [{ nodeId: 1, x: 1, y: 1, width: 10, height: 10 }],
    operationEvidence,
    frame: {
      ...operationFrame,
      contentHeight: viewport.height + Math.max(actualScrollY, 0),
    },
    targetVisible: true,
    ...physicalProvenance,
  };
  fs.writeFileSync(rawPath, JSON.stringify(rawReport));
  const chromeReceipt = {
    schema: "krr-html84-chrome-condition-v1",
    status: "observed",
    conditionId: operation.conditionId,
    caseId: entry.id,
    boundaryState: state,
    operationKind: operation.operationKind,
    sourceSha256: sourceSha,
    binarySha256: binarySha,
    viewport,
    browserExecutablePath: binaryPath,
    browserExecutableSha256: binarySha,
    capturePath: png,
    captureSha256: pngSha,
    fontReadiness: { status: "loaded" },
    state: rawState,
    boundary: { state },
    ...physicalProvenance,
  };
  fs.writeFileSync(chromeReceiptPath, JSON.stringify(chromeReceipt));
  const condition = {
    conditionId: operation.conditionId,
    caseId: entry.id,
    state,
    operationKind: operation.operationKind,
    ...(operation.targetSelector ? { targetSelector: operation.targetSelector } : {}),
    viewport,
    sourceSha256: sourceSha,
    binarySha256: binarySha,
    binaryPath,
    rawKrrReportPath: rawPath,
    rawKrrReportSha256: sha256File(rawPath),
    candidate: manifest,
  };
  const { candidate, rawKrrReportPath, rawKrrReportSha256, ...tuple } = condition;
  void candidate;
  void rawKrrReportPath;
  void rawKrrReportSha256;
  return {
    candidate: condition,
    trusted: {
      ...tuple,
      chromeReceiptPath,
      chromeReceiptSha256: sha256File(chromeReceiptPath),
      trusted: manifest,
    },
  };
}
