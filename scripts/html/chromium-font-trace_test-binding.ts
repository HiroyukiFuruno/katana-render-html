import { expect } from "bun:test";
import { readChromiumFontBinding } from "./chromium-font-binding";
import { observerLaunchArguments } from "./chromium-font-capture";
import { processId, sessionId } from "./chromium-font-trace_test-fixture";

export function assertCaptureBinding(
  filePath: string,
  fileSha: string,
  tracePath: string,
  traceSha256: string,
): void {
  const expected = {
    conditionId: "fixture-condition",
    sourceSha256: fileSha,
    viewport: { width: 320, height: 240, scale: 1 },
    browserExecutablePath: filePath,
    browserExecutableSha256: fileSha,
    capturePath: filePath,
    captureSha256: fileSha,
  };
  const binding = {
    ...expected,
    schema: "krr-chromium-font-capture-v1",
    tracePath,
    traceSha256,
    sessionId,
    argv: [filePath, ...observerLaunchArguments(sessionId, tracePath)],
    processId,
    actualExitCode: 0,
  };
  expect(readChromiumFontBinding(binding, expected).instances).toHaveLength(1);
  for (const mutation of [
    { conditionId: "other-condition" },
    { sourceSha256: "b".repeat(64) },
    { viewport: { ...expected.viewport, scale: 2 } },
    { actualExitCode: 1 },
    { processId: 0 },
    { traceSha256: "b".repeat(64) },
    { argv: binding.argv.slice(0, -1) },
    { unexpected: true },
  ])
    expect(() => readChromiumFontBinding({ ...binding, ...mutation }, expected)).toThrow();
}
