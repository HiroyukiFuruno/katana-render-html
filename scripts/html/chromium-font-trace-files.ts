import { createHash } from "node:crypto";
import fs from "node:fs";

export class ChromiumFontFileValidation {
  readonly #files = new Map<string, { stamp: string; digest: string }>();

  readDigest(file: string): string {
    const stamp = fontFileStamp(file);
    const previous = this.#files.get(file);
    if (previous && previous.stamp !== stamp) throw new Error("physical font file changed");
    const digest =
      previous?.digest ?? createHash("sha256").update(fs.readFileSync(file)).digest("hex");
    if (fontFileStamp(file) !== stamp) throw new Error("physical font file changed");
    this.#files.set(file, { stamp, digest });
    return digest;
  }

  verifyUnchanged(): void {
    try {
      for (const [file, { stamp }] of this.#files) {
        if (fontFileStamp(file) !== stamp) throw new Error("font file identity differs");
      }
    } catch {
      throw new Error("physical font file changed during trace validation");
    }
  }
}

function fontFileStamp(file: string): string {
  const stat = fs.statSync(file, { bigint: true });
  return [stat.dev, stat.ino, stat.mode, stat.size, stat.mtimeNs, stat.ctimeNs].join(",");
}
