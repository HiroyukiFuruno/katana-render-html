import fs from "node:fs";
import path from "node:path";
import {
  digestFileRecords,
  type FileRecord,
} from "katana-render-validation/native-build/file-records";
import type { CatalogCaptureProducerContext } from "./catalog-capture-producer-context";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { createCatalogStage90ConditionPlan } from "./stage-score-suite";
import {
  objectConditions,
  rawCaptureCondition,
  requiredString,
  suiteFixture,
} from "./stage-score-suite_test_fixtures";
import { type JsonObject, producerTools } from "./stage-score-suite_test_types";

export function rawCaptureFixture(): {
  manifest: JsonObject;
  plan: JsonObject;
  planPath: string;
  producerContext: CatalogCaptureProducerContext;
  cleanup: () => void;
} {
  const suite = suiteFixture();
  const plan = createCatalogStage90ConditionPlan();
  const planPath = path.join(
    path.dirname(objectConditions(suite.value)[0]?.rawKrrReportPath as string),
    "plan.json",
  );
  fs.writeFileSync(planPath, JSON.stringify(plan));
  const firstCondition = objectConditions(suite.value)[0];
  if (!firstCondition) throw new Error("missing suite binary fixture");
  const binaryPath = requiredString(firstCondition.binaryPath, "suite binary path");
  const binarySha256 = requiredString(firstCondition.binarySha256, "suite binary SHA");
  const buildReport = path.join(path.dirname(planPath), "capture-build.jsonl");
  fs.writeFileSync(
    buildReport,
    `${JSON.stringify({
      reason: "compiler-artifact",
      executable: binaryPath,
      target: { name: "katana_render_html", kind: ["lib"] },
      profile: { test: true },
    })}\n`,
  );
  const binaryProofPath = path.join(path.dirname(planPath), "capture-binary-proof.json");
  fs.writeFileSync(
    binaryProofPath,
    JSON.stringify({
      schema: "krr-html84-capture-binary-v1",
      buildReport,
      buildReportSha256: sha256File(buildReport),
      source: binaryPath,
      path: binaryPath,
      sha256: binarySha256,
    }),
  );
  const sourceFile: FileRecord = {
    path: process.execPath,
    sha256: sha256File(process.execPath),
    size: fs.statSync(process.execPath).size,
  };
  const sourceManifestPath = path.join(path.dirname(planPath), "source-manifest.json");
  const producerContext: CatalogCaptureProducerContext = {
    schema: "krr-html84-capture-producer-context-v1",
    role: "before",
    sourceManifest: {
      path: sourceManifestPath,
      sha256: "",
      digest: digestFileRecords([sourceFile]),
    },
    tools: {} as CatalogCaptureProducerContext["tools"],
    playwrightFiles: [],
    os: { release: "test", version: "test" },
    fontEnvironment: {
      schema: "krr-font-environment-v1",
      cacheable: true,
      platform: "test",
      inventorySha256: "1".repeat(64),
      recordCount: 1,
      missReasons: [],
      pythonVersion: "3.14.3",
      pythonExecutableSha256: "2".repeat(64),
    },
  };
  const sourceManifest = {
    schema: "krr-native-build-source-manifest-v1",
    digest: producerContext.sourceManifest.digest,
    files: [sourceFile],
  };
  fs.writeFileSync(sourceManifestPath, `${JSON.stringify(sourceManifest)}\n`);
  producerContext.sourceManifest.sha256 = sha256File(sourceManifestPath);
  producerContext.tools = producerTools;
  const trustedById = new Map(
    objectConditions(suite.trustedPlan).map((condition) => [
      condition.conditionId as string,
      condition,
    ]),
  );
  const conditions = objectConditions(suite.value).map((condition) =>
    rawCaptureCondition(condition, trustedById.get(condition.conditionId as string)),
  );
  const catalogPath = path.resolve("tests/fixtures/html/feature-catalog.json");
  return {
    manifest: {
      schema: "krr-html84-catalog-captures-v2",
      profile: "catalog-stage90-captures",
      threshold: 90,
      acceptance: false,
      catalogPath,
      catalogSha256: sha256File(catalogPath),
      planPath,
      planSha256: sha256File(planPath),
      binaryPath,
      binarySha256,
      binaryProof: { path: binaryProofPath, sha256: sha256File(binaryProofPath) },
      currentBuild: {
        path: buildReport,
        sha256: sha256File(buildReport),
        source: binaryPath,
        binarySha256,
      },
      chromeRuntimeVersion: "chrome-test-runtime/1",
      producerContext: producerContext as unknown as JsonValue,
      conditions,
    },
    plan: plan as unknown as JsonObject,
    planPath,
    producerContext,
    cleanup: suite.cleanup,
  };
}

export function reuseContext(fixture: ReturnType<typeof rawCaptureFixture>) {
  const manifest = fixture.manifest;
  const binaryPath = requiredString(manifest.binaryPath, "fixture binary path");
  const binarySha256 = requiredString(manifest.binarySha256, "fixture binary SHA");
  return {
    planPath: fixture.planPath,
    binaryPath,
    chromeExecutablePath: binaryPath,
    chromeExecutableSha256: binarySha256,
    chromeRuntimeVersion: "chrome-test-runtime/1",
    producerContext: fixture.producerContext,
  };
}
