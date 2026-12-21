import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import type { FeatureCatalog } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import { parseTrustedPerformance } from "./stage-score-parse";
import type {
  CanonicalReport,
  TrustedImageExpectation,
  TrustedPerformance,
} from "./stage-score-types";
import { record } from "./stage-score-values";

export function canonicalSourceSha(
  reports: CanonicalReport[],
  tocReports: CanonicalReport[],
): string {
  const all = [...reports, ...tocReports];
  const source = all[0]?.htmlSha256;
  if (!source || all.some((report) => report.htmlSha256 !== source))
    throw new Error("canonical source SHA differs");
  if (all.some((report) => sha256File(report.htmlPath) !== source))
    throw new Error("canonical source file changed");
  return source;
}

function canonicalCaseId(catalog: FeatureCatalog, htmlPath: string): string {
  const fixture = path.resolve(htmlPath);
  const entry = [...catalog.visualAspects, ...catalog.scriptCases].find(
    (item) => path.resolve("tests/fixtures/html", item.fixture) === fixture,
  );
  if (!entry) throw new Error(`canonical manifest fixture is absent from catalog: ${htmlPath}`);
  return entry.id;
}

export function canonicalScrollImages(
  report: CanonicalReport,
  catalog: FeatureCatalog,
): TrustedImageExpectation[] {
  if (!report.scrolls || report.scrolls.length === 0)
    throw new Error("canonical scroll manifest has no scrolls");
  const caseId = canonicalCaseId(catalog, report.htmlPath);
  return report.scrolls.map((scroll) => ({
    key: `${caseId}/${report.viewport.width}x${report.viewport.height}@${report.viewport.scale}/initial/scroll/${scroll.name}`,
    caseId,
    viewport: report.viewport,
    state: "initial",
    kind: "scroll",
    actualScrollY: scroll.actual,
    maxScrollY: report.maxScrollY,
    viewportHeight: report.viewport.height,
    sourceSha256: report.htmlSha256,
    referenceSha256: sha256File(resolveArtifact(scroll.capturePath)),
  }));
}

export function canonicalTocImages(
  report: CanonicalReport,
  catalog: FeatureCatalog,
): TrustedImageExpectation[] {
  if (!report.entries || report.entries.length === 0)
    throw new Error("canonical TOC manifest has no entries");
  const caseId = canonicalCaseId(catalog, report.htmlPath);
  return report.entries.map((entry) => ({
    key: `${caseId}/${report.viewport.width}x${report.viewport.height}@${report.viewport.scale}/initial/toc/${entry.destination}`,
    caseId,
    viewport: report.viewport,
    state: "initial",
    kind: "toc",
    actualScrollY: entry.scrollY,
    maxScrollY: report.maxScrollY,
    viewportHeight: report.viewport.height,
    sourceSha256: report.htmlSha256,
    referenceSha256: sha256File(resolveArtifact(entry.capturePath)),
  }));
}

export function resolveArtifact(file: string): string {
  const resolved = path.resolve(file);
  if (!fs.existsSync(resolved)) throw new Error(`canonical capture is missing: ${file}`);
  return resolved;
}

export function readCanonicalPerformance(file: string): TrustedPerformance {
  const value = JSON.parse(fs.readFileSync(path.resolve(file), "utf8")) as JsonValue;
  if (!record(value) || !record(value.performance))
    throw new Error("canonical performance report is missing performance");
  return parseTrustedPerformance(value.performance);
}
