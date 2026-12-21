import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { assertCatalogComplete, loadFeatureCatalog } from "./feature-catalog";
import {
  canonicalScrollImages,
  canonicalSourceSha,
  canonicalTocImages,
  readCanonicalPerformance,
} from "./stage-score-artifacts";
import {
  type CanonicalReport,
  STAGE90_THRESHOLD,
  type TrustedStage90Expectations,
} from "./stage-score-types";
import { finite, record, sha, text } from "./stage-score-values";

export function loadCanonicalTrustedExpectations(
  catalogPath: string,
  scrollManifestPaths: string[],
  tocManifestPaths: string[],
  binarySha256: string,
  performanceReportPath: string,
): TrustedStage90Expectations {
  const catalog = loadFeatureCatalog(catalogPath);
  assertCatalogComplete(catalog);
  if (scrollManifestPaths.length === 0) throw new Error("canonical scroll manifests are required");
  const scrollReports = scrollManifestPaths.map((file) => readCanonicalManifest(file));
  const tocReports = tocManifestPaths.map((file) => readCanonicalManifest(file));
  const sourceSha256 = canonicalSourceSha(scrollReports, tocReports);
  const images = [
    ...scrollReports.flatMap((report) => canonicalScrollImages(report, catalog)),
    ...tocReports.flatMap((report) => canonicalTocImages(report, catalog)),
  ];
  if (images.length === 0) throw new Error("canonical manifests contain no images");
  const performance = readCanonicalPerformance(performanceReportPath);
  return {
    profile: "stage90",
    threshold: STAGE90_THRESHOLD,
    sourceSha256,
    binarySha256: sha(binarySha256, "binary SHA"),
    images,
    tocKeys: images.filter((image) => image.kind === "toc").map((image) => image.key),
    performance,
  };
}

export function readCanonicalManifest(file: string): CanonicalReport {
  const value = JSON.parse(fs.readFileSync(path.resolve(file), "utf8")) as JsonValue;
  if (
    !record(value) ||
    typeof value.htmlPath !== "string" ||
    typeof value.htmlSha256 !== "string" ||
    !record(value.viewport)
  )
    throw new Error(`invalid canonical manifest: ${file}`);
  const viewport = value.viewport;
  if (
    typeof viewport.width !== "number" ||
    typeof viewport.height !== "number" ||
    typeof viewport.scale !== "number"
  )
    throw new Error(`invalid canonical viewport: ${file}`);
  return {
    htmlPath: value.htmlPath,
    htmlSha256: sha(value.htmlSha256, "manifest source SHA"),
    viewport: { width: viewport.width, height: viewport.height, scale: viewport.scale },
    maxScrollY: finite(value.maxScrollY, "manifest maxScrollY"),
    ...(Array.isArray(value.scrolls) ? { scrolls: value.scrolls.map(parseCanonicalScroll) } : {}),
    ...(Array.isArray(value.entries) ? { entries: value.entries.map(parseCanonicalEntry) } : {}),
  };
}

function parseCanonicalScroll(value: JsonValue): {
  name: string;
  actual: number;
  capturePath: string;
} {
  if (!record(value)) throw new Error("invalid canonical scroll");
  return {
    name: text(value.name, "scroll name"),
    actual: finite(value.actual, "actual scroll"),
    capturePath: text(value.capturePath, "scroll capture"),
  };
}

function parseCanonicalEntry(value: JsonValue): {
  destination: string;
  hash: string;
  capturePath: string;
  targetVisible: boolean;
  scrollY: number;
} {
  if (!record(value) || value.targetVisible !== true)
    throw new Error("invalid canonical TOC entry");
  const destination = text(value.destination, "TOC destination");
  const hash = text(value.hash, "TOC hash");
  if (hash !== `#${destination}`) throw new Error("canonical TOC hash differs");
  return {
    destination,
    hash,
    capturePath: text(value.capturePath, "TOC capture"),
    targetVisible: true,
    scrollY: finite(value.scrollY, "TOC scroll"),
  };
}
