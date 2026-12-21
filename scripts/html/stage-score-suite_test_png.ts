import fs from "node:fs";
import path from "node:path";
import type { Viewport } from "./stage-score-suite_test_types";

export function viewportPng(temporary: string, viewport: Viewport): string {
  const png = path.join(temporary, `${viewport.width}x${viewport.height}.png`);
  if (fs.existsSync(png)) return png;
  const result = Bun.spawnSync([
    "magick",
    "-size",
    `${viewport.width}x${viewport.height}`,
    "xc:white",
    png,
  ]);
  if (result.exitCode !== 0)
    throw new Error(`failed to create ${viewport.width}x${viewport.height} PNG`);
  return png;
}
