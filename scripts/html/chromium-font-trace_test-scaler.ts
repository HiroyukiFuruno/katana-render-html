import { expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { readChromiumFontTrace } from "./chromium-font-trace";
import { coreTextCases } from "./chromium-font-trace_test-coretext";
import { descriptorCases } from "./chromium-font-trace_test-descriptors";
import { sessionId } from "./chromium-font-trace_test-fixture";
import { scalerFixture } from "./chromium-font-trace_test-scaler-fixture";
import { variationCases } from "./chromium-font-trace_test-variations";

test("used scaler rejections are granular and redact trace values", () => {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "krr-font-trace-")));
  try {
    const data = scalerFixture(root);
    const { fontPath } = data;
    const cases = [...descriptorCases(data), ...variationCases(data), ...coreTextCases(data)];
    for (const fixture of cases) {
      if (fixture.ok) {
        const tracePath = path.join(root, `${fixture.name}.json`);
        const trace = JSON.stringify({ traceEvents: fixture.events });
        fs.writeFileSync(tracePath, trace);
        const traceSha256 = createHash("sha256").update(trace).digest("hex");
        expect(readChromiumFontTrace({ tracePath, traceSha256, sessionId }).instances).toHaveLength(
          1,
        );
        continue;
      }
      const message = traceRejection(root, fixture.name, fixture.events);
      expect(message).toBe(`used strike has no joined scaler: ${fixture.code}`);
      expect(message).not.toContain(root);
      expect(message).not.toContain(fontPath);
      expect(message).not.toContain("Fixture-Regular");
      expect(message).not.toContain("1196445523");
    }
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

export function traceRejection(
  directory: string,
  name: string,
  events: readonly Record<string, unknown>[],
): string {
  const tracePath = path.join(directory, `${name}.json`);
  const trace = JSON.stringify({ traceEvents: events });
  fs.writeFileSync(tracePath, trace);
  const traceSha256 = createHash("sha256").update(trace).digest("hex");
  try {
    readChromiumFontTrace({ tracePath, traceSha256, sessionId });
  } catch (error) {
    return error instanceof Error ? error.message : String(error);
  }
  throw new Error("expected Chromium font trace rejection");
}
