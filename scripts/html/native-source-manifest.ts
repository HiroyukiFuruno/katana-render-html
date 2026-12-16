import { parseArgs } from "node:util";
import type { BuildSourceManifest } from "katana-render-validation/native-build/file-records";
import { captureNativeSourceManifest } from "katana-render-validation/native-build/git-source-manifest";

/** HTML性能証跡が使うsource manifestの所有側入口。検査本体は共通repoに置く。 */
export function captureHtmlNativeSourceManifest(repositoryRoot: string): BuildSourceManifest {
  return captureNativeSourceManifest(repositoryRoot);
}

export function captureHtmlCoverageSourceInputs(repositoryRoot: string) {
  const source = captureHtmlNativeSourceManifest(repositoryRoot);
  return {
    schema: "krr-native-coverage-source-inputs-v1" as const,
    sourceDigest: source.digest,
    coverageInputDigest: source.digest,
  };
}

if (import.meta.main) {
  const { values } = parseArgs({
    args: Bun.argv.slice(2),
    options: { root: { type: "string" }, "coverage-inputs": { type: "boolean" } },
    strict: true,
  });
  if (!values.root) {
    throw new Error("usage: bun native-source-manifest.ts --root <repository-root> [--coverage-inputs]");
  }
  const result = values["coverage-inputs"]
    ? captureHtmlCoverageSourceInputs(values.root)
    : captureHtmlNativeSourceManifest(values.root);
  process.stdout.write(`${JSON.stringify(result)}\n`);
}
