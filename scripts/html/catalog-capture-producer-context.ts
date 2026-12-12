import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import {
  canonicalRegularFile,
  type FileRecord,
  fileSha256,
  parseSourceManifest,
  verifyFileRecord,
} from "katana-render-validation/native-build/file-records";
import {
  collectRuntimeBundleToolFingerprint,
  type RuntimeBundleToolFingerprint,
} from "katana-render-validation/native-build/runtime-bundle-tool-fingerprint";
import {
  captureFontEnvironment,
  isFontEnvironment,
  type FontEnvironment,
} from "katana-render-validation/native-build/font-environment";
import { captureHtmlNativeSourceManifest } from "./native-source-manifest";

export {
  captureFontEnvironment,
  isFontEnvironment,
  type FontEnvironment,
} from "katana-render-validation/native-build/font-environment";

export interface CatalogCaptureProducerContext {
  schema: "krr-html84-capture-producer-context-v1";
  role: "before" | "after";
  sourceManifest: { path: string; sha256: string; digest: string };
  tools: RuntimeBundleToolFingerprint;
  playwrightFiles: FileRecord[];
  os: { release: string; version: string };
  fontEnvironment?: FontEnvironment;
}

export function captureCatalogProducerContext(
  outputDirectory: string,
  role: "before" | "after",
  repositoryRoot = path.resolve("."),
): CatalogCaptureProducerContext {
  const source = captureHtmlNativeSourceManifest(repositoryRoot);
  const sourcePath = path.join(outputDirectory, `catalog-source-manifest-${role}.json`);
  const sourceBytes = Buffer.from(`${JSON.stringify(source)}\n`);
  fs.writeFileSync(sourcePath, sourceBytes, { flag: "wx" });
  const sourceSha256 = fileSha256(sourcePath);
  const playwrightFiles = capturePlaywrightFiles();
  const fontEnvironment = captureFontEnvironment(repositoryRoot);
  return {
    schema: "krr-html84-capture-producer-context-v1",
    role,
    sourceManifest: { path: sourcePath, sha256: sourceSha256, digest: source.digest },
    tools: collectRuntimeBundleToolFingerprint(repositoryRoot),
    playwrightFiles,
    os: { release: os.release(), version: os.version() },
    fontEnvironment,
  };
}

export function assertCatalogProducerContext(value: unknown): CatalogCaptureProducerContext {
  if (!isContext(value)) throw new Error("invalid catalog capture producer context");
  canonicalRegularFile(value.sourceManifest.path, "catalog source manifest");
  if (fileSha256(value.sourceManifest.path) !== value.sourceManifest.sha256)
    throw new Error("catalog source manifest SHA differs");
  const parsed = parseSourceManifest(value.sourceManifest.path);
  if (parsed.digest !== value.sourceManifest.digest)
    throw new Error("catalog source manifest identity differs");
  for (const file of value.playwrightFiles) verifyFileRecord(file, "Playwright file");
  return value;
}

export function sameCatalogProducerContext(leftValue: unknown, rightValue: unknown): boolean {
  return catalogProducerContextChanges(leftValue, rightValue).length === 0;
}

export function catalogProducerContextChanges(leftValue: unknown, rightValue: unknown): string[] {
  const left = assertCatalogProducerContext(leftValue);
  const right = assertCatalogProducerContext(rightValue);
  const changes: string[] = [];
  if (
    left.sourceManifest.sha256 !== right.sourceManifest.sha256 ||
    left.sourceManifest.digest !== right.sourceManifest.digest
  )
    changes.push("sourceManifest");
  for (const name of ["tools", "playwrightFiles", "os", "fontEnvironment"] as const) {
    if (JSON.stringify(left[name]) !== JSON.stringify(right[name])) changes.push(name);
  }
  return changes;
}

function capturePlaywrightFiles(): FileRecord[] {
  const require = createRequire(import.meta.url);
  const roots = ["playwright", "playwright-core"].map((name) =>
    packageRoot(path.dirname(require.resolve(name)), name),
  );
  const files = new Map<string, FileRecord>();
  const directories = new Set<string>();
  for (const root of roots) collectDirectory(fs.realpathSync(root), directories, files);
  return [...files.values()].sort((left, right) => left.path.localeCompare(right.path));
}

function packageRoot(start: string, name: string): string {
  let current = start;
  while (true) {
    if (fs.existsSync(path.join(current, "package.json"))) return fs.realpathSync(current);
    const parent = path.dirname(current);
    if (parent === current) throw new Error(`${name} package root is unavailable`);
    current = parent;
  }
}

function collectDirectory(
  directory: string,
  directories: Set<string>,
  files: Map<string, FileRecord>,
): void {
  if (directories.has(directory)) return;
  directories.add(directory);
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const resolved = fs.realpathSync(path.join(directory, entry.name));
    if (fs.statSync(resolved).isDirectory()) collectDirectory(resolved, directories, files);
    else {
      const record: FileRecord = {
        path: canonicalRegularFile(resolved, "Playwright file"),
        sha256: fileSha256(resolved),
        size: fs.statSync(resolved).size,
      };
      verifyFileRecord(record, "Playwright file");
      files.set(record.path, record);
    }
  }
}

function isContext(value: unknown): value is CatalogCaptureProducerContext {
  if (typeof value !== "object" || value === null) return false;
  const record = value as Record<string, unknown>;
  const source = record.sourceManifest as Record<string, unknown> | null;
  const osInfo = record.os as Record<string, unknown> | null;
  return (
    record.schema === "krr-html84-capture-producer-context-v1" &&
    (record.role === "before" || record.role === "after") &&
    typeof record.sourceManifest === "object" &&
    source !== null &&
    typeof source?.path === "string" &&
    /^[0-9a-f]{64}$/.test(String(source.sha256)) &&
    /^[0-9a-f]{64}$/.test(String(source.digest)) &&
    isTools(record.tools) &&
    Array.isArray(record.playwrightFiles) &&
    record.playwrightFiles.every(isFileRecord) &&
    osInfo !== null &&
    typeof osInfo?.release === "string" &&
    typeof osInfo?.version === "string" &&
    isFontEnvironment(record.fontEnvironment)
  );
}

function isFileRecord(value: unknown): value is FileRecord {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const record = value as Record<string, unknown>;
  return (
    typeof record.path === "string" &&
    /^[0-9a-f]{64}$/.test(String(record.sha256)) &&
    typeof record.size === "number" &&
    Number.isSafeInteger(record.size) &&
    record.size >= 0
  );
}

function isTools(value: unknown): value is RuntimeBundleToolFingerprint {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const tools = value as Record<string, unknown>;
  if (
    tools.schema !== "krr-runtime-bundle-tool-fingerprint-v1" ||
    typeof tools.platform !== "string" ||
    typeof tools.arch !== "string" ||
    !Array.isArray(tools.environment)
  )
    return false;
  const identities = tools.tools;
  if (typeof identities !== "object" || identities === null || Array.isArray(identities))
    return false;
  const identityRecord = identities as Record<string, unknown>;
  if (
    !isToolIdentity(identityRecord.bun) ||
    !isToolIdentity(identityRecord.just) ||
    !isToolIdentity(identityRecord.node) ||
    !isToolIdentity(identityRecord.bash) ||
    !isToolIdentity(identityRecord.moon, ["wrapperSha256", "utilsSha256", "packageSha256"])
  )
    return false;
  return tools.environment.every((entry) => {
    if (typeof entry !== "object" || entry === null || Array.isArray(entry)) return false;
    const environment = entry as Record<string, unknown>;
    return (
      typeof environment.name === "string" && /^[0-9a-f]{64}$/.test(String(environment.valueSha256))
    );
  });
}

function isToolIdentity(value: unknown, extraKeys: string[] = []): boolean {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const identity = value as Record<string, unknown>;
  return (
    typeof identity.version === "string" &&
    /^[0-9a-f]{64}$/.test(String(identity.executableSha256)) &&
    extraKeys.every((key) => /^[0-9a-f]{64}$/.test(String(identity[key])))
  );
}
