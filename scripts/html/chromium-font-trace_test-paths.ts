import { expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { buildJoinedStaticFontTrace } from "./chromium-font-test-support";
import { readChromiumFontTrace } from "./chromium-font-trace";
import { processId, sessionId } from "./chromium-font-trace_test-fixture";
import { traceRejection } from "./chromium-font-trace_test-scaler";

test("accepted physical aliases retain the render proof without a supplemental path", () => {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "krr-font-trace-")));
  try {
    const fontPath = path.join(root, "font.bin");
    const aliasPath = path.join(root, "font-alias.bin");
    const fontBytes = Buffer.from("fixture-font-bytes");
    fs.writeFileSync(fontPath, fontBytes);
    fs.linkSync(fontPath, aliasPath);
    const physicalSha = createHash("sha256").update(fontBytes).digest("hex");
    const events = buildJoinedStaticFontTrace({
      sessionId,
      processId,
      physicalFilePath: fontPath,
      physicalFileSha256: physicalSha,
      descriptorSha256: "c".repeat(64),
      descriptorLength: fontBytes.length,
    }).events;
    const scaler = events[2] as Record<string, unknown>;
    const aliasScaler = {
      ...scaler,
      args: {
        ...(scaler.args as Record<string, unknown>),
        actualFont: JSON.stringify({
          ...(JSON.parse((scaler.args as Record<string, unknown>).actualFont as string) as Record<
            string,
            unknown
          >),
          postScriptName: "Fixture-Alias",
          descriptorURL: aliasPath,
        }),
      },
    };
    const tracePath = path.join(root, "aliases.json");
    const trace = JSON.stringify({ traceEvents: [...events, aliasScaler] });
    fs.writeFileSync(tracePath, trace);
    const traceSha256 = createHash("sha256").update(trace).digest("hex");
    const result = readChromiumFontTrace({ tracePath, traceSha256, sessionId });
    expect(result.instances).toHaveLength(1);
    expect(result.instances[0]?.paintSerials).toEqual([1]);
    expect(result.instances[0]?.physicalFilePath).toBeUndefined();
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("existing unreadable descriptor rejects without exposing its path", () => {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "krr-font-trace-")));
  try {
    const fontPath = path.join(root, "font.bin");
    const fontBytes = Buffer.from("fixture-font-bytes");
    fs.writeFileSync(fontPath, fontBytes);
    const physicalSha = createHash("sha256").update(fontBytes).digest("hex");
    const events = buildJoinedStaticFontTrace({
      sessionId,
      processId,
      physicalFilePath: fontPath,
      physicalFileSha256: physicalSha,
      descriptorSha256: "f".repeat(64),
      descriptorLength: fontBytes.length,
    }).events.map((item) =>
      item.name === "scaler-font"
        ? {
            ...item,
            args: {
              ...(item.args as Record<string, unknown>),
              actualFont: JSON.stringify({
                ...(JSON.parse(
                  (item.args as Record<string, unknown>).actualFont as string,
                ) as Record<string, unknown>),
                descriptorURL: root,
              }),
            },
          }
        : item,
    );
    const message = traceRejection(root, "unreadable", events);
    expect(message).toBe("observer-scaler-file-read-failed");
    expect(message).not.toContain(root);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
