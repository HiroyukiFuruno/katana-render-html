import { execFileSync } from "node:child_process";
import path from "node:path";
import { canonicalRegularFile } from "katana-render-validation/native-build/file-records";
import { z } from "zod";

const cargoPackages = z.object({
  packages: z.array(z.object({ name: z.string(), manifest_path: z.string() })),
});

let fixturePackageRoot: string | undefined;

export function svgFontFixture(relativePath: string): string {
  if (fixturePackageRoot === undefined) {
    const repositoryRoot = path.resolve(import.meta.dir, "../..");
    const metadata = execFileSync("cargo", ["metadata", "--locked", "--format-version", "1"], {
      cwd: repositoryRoot,
      encoding: "utf8",
      maxBuffer: 32 * 1024 * 1024,
    });
    const candidates = cargoPackages.parse(JSON.parse(metadata)).packages.filter(
      (entry) => entry.name === "katana-svg-engine",
    );
    const [dependency] = candidates;
    if (!dependency || candidates.length !== 1) {
      throw new Error("Cargo metadata must identify one katana-svg-engine for HTML font tests");
    }
    fixturePackageRoot = path.dirname(
      canonicalRegularFile(dependency.manifest_path, "SVG engine Cargo manifest"),
    );
  }
  return canonicalRegularFile(path.join(fixturePackageRoot, relativePath), "HTML font fixture");
}
