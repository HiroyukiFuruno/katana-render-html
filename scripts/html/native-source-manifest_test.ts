import { describe, expect, test } from "bun:test";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { assertCurrentGitSourceSet } from "katana-render-validation/native-build/git-source-manifest";
import { captureHtmlNativeSourceManifest } from "./native-source-manifest";

describe("HTML native source scope", () => {
  test("captures and rechecks the candidate repository through shared validation", () => {
    const repositoryRoot = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "html-source-")));
    try {
      execFileSync("git", ["init", "--quiet", repositoryRoot]);
      fs.writeFileSync(path.join(repositoryRoot, "z.html"), "<p>fixture</p>");
      fs.writeFileSync(path.join(repositoryRoot, "a.html"), "<main>fixture</main>");
      execFileSync("git", ["-C", repositoryRoot, "add", "--", "z.html"]);
      const manifest = captureHtmlNativeSourceManifest(repositoryRoot);

      expect(manifest.schema).toBe("krr-native-build-source-manifest-v1");
      expect(manifest.files.map((file) => file.path)).toEqual([
        path.join(repositoryRoot, "a.html"), path.join(repositoryRoot, "z.html"),
      ]);
      assertCurrentGitSourceSet(repositoryRoot, manifest.files);

      const result = Bun.spawnSync([
        process.execPath,
        path.join(import.meta.dir, "native-source-manifest.ts"),
        "--root",
        repositoryRoot,
        "--coverage-inputs",
      ]);
      expect(result.exitCode).toBe(0);
      expect(JSON.parse(result.stdout.toString())).toEqual({
        schema: "krr-native-coverage-source-inputs-v1",
        sourceDigest: manifest.digest,
        coverageInputDigest: manifest.digest,
      });
    } finally {
      fs.rmSync(repositoryRoot, { recursive: true });
    }
  });
});
