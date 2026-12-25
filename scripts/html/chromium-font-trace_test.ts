import "./chromium-font-trace_test-scaler";
import "./chromium-font-trace_test-paths";
import { expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { ChromiumFontFileValidation, readChromiumFontTrace } from "./chromium-font-trace";
import { assertCaptureBinding } from "./chromium-font-trace_test-binding";
import { event, joinFixture, processId, sessionId } from "./chromium-font-trace_test-fixture";

test("Chromium font trace join is strict and table-driven", () => {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "krr-font-trace-")));
  try {
    const {
      fontPath,
      fontBytes,
      physicalSha,
      valid,
      base,
      variableValid,
      variableDuplicateAxis,
      staticMissingCoordinates,
      relativePathValid,
      unknownFvar,
    } = joinFixture(root);
    const partialJoin = [
      ...valid,
      event("strike-cache", {
        paintSerial: 1,
        cacheHit: false,
        descriptorSHA256: "c".repeat(64),
        descriptorLength: fontBytes.length,
        descriptorChecksum: 2,
      }),
    ];
    const malformedTarget = [
      ...valid,
      {
        cat: "katana.font-observer",
        name: "scaler-font",
        pid: processId,
        args: { observerSessionId: sessionId },
      },
    ];
    const malformedOtherSession = [
      ...valid,
      {
        cat: "katana.font-observer",
        name: "scaler-font",
        pid: processId,
        args: { observerSessionId: "other-session" },
      },
    ];
    const cases = [
      { name: "joined static instance", events: valid, ok: true, expectedFvar: false },
      {
        name: "static missing coordinates",
        events: staticMissingCoordinates,
        ok: true,
        expectedFvar: false,
      },
      { name: "relative existing path", events: relativePathValid, ok: true, expectedFvar: false },
      { name: "joined variable instance", events: variableValid, ok: true, expectedFvar: true },
      { name: "duplicate variable axis is rejected", events: variableDuplicateAxis, ok: false },
      { name: "unknown fvar is rejected", events: unknownFvar, ok: false },
      { name: "partial descriptor join is rejected", events: partialJoin, ok: false },
      { name: "malformed target event is rejected", events: malformedTarget, ok: false },
      {
        name: "malformed other session is ignored",
        events: malformedOtherSession,
        ok: true,
        expectedFvar: false,
      },
      { name: "standalone scaler is rejected", events: [valid[2]], ok: false },
      { name: "missing retained end is rejected", events: valid.slice(0, 3), ok: false },
      {
        name: "physical bytes mismatch is rejected",
        events: valid.map((item) =>
          item.name === "scaler-font"
            ? {
                ...item,
                args: {
                  ...(item.args as Record<string, unknown>),
                  actualFont: JSON.stringify({
                    ...(JSON.parse(base.actualFont as string) as Record<string, unknown>),
                    physicalFileSHA256: "b".repeat(64),
                  }),
                },
              }
            : item,
        ),
        ok: false,
      },
    ];
    for (const fixture of cases) {
      const tracePath = path.join(root, `${fixture.name.replaceAll(" ", "-")}.json`);
      const trace = JSON.stringify({ traceEvents: fixture.events });
      fs.writeFileSync(tracePath, trace);
      const traceSha256 = createHash("sha256").update(trace).digest("hex");
      if (fixture.ok) {
        const result = readChromiumFontTrace({ tracePath, traceSha256, sessionId });
        expect(result.instances).toHaveLength(1);
        expect(result.instances[0]?.paintSerials).toEqual([1]);
        expect(result.instances[0]?.fvarTablePresent).toBe(fixture.expectedFvar);
        if (fixture.name === "joined static instance") {
          expect(result.instances[0]?.physicalFilePath).toBe(fontPath);
          assertCaptureBinding(fontPath, physicalSha, tracePath, traceSha256);
        }
        if (fixture.name === "relative existing path")
          expect(result.instances[0]?.physicalFilePath).toBeUndefined();
      } else {
        expect(() => readChromiumFontTrace({ tracePath, traceSha256, sessionId })).toThrow();
      }
    }
    const tracePath = path.join(root, "joined-static-instance.json");
    const traceSha256 = createHash("sha256").update(fs.readFileSync(tracePath)).digest("hex");
    const files = new ChromiumFontFileValidation();
    const before = readChromiumFontTrace({ tracePath, traceSha256, sessionId }, files);
    expect(readChromiumFontTrace({ tracePath, traceSha256, sessionId }, files)).toEqual(before);
    fs.writeFileSync(fontPath, Buffer.alloc(fontBytes.length, 1));
    expect(() => files.verifyUnchanged()).toThrow(
      "physical font file changed during trace validation",
    );
    expect(() => readChromiumFontTrace({ tracePath, traceSha256, sessionId }, files)).toThrow(
      "observer-scaler-file-read-failed",
    );
    expect(() => readChromiumFontTrace({ tracePath, traceSha256, sessionId })).toThrow(
      "observer-scaler-file-digest-mismatch",
    );
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
