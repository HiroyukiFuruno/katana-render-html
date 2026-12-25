import fs from "node:fs";
import { readKrrDynamicCapture } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { strictPath, strictRecord, strictText } from "./stage-score-provenance";
import type { Html84ConditionIdentity } from "./stage-score-types";

export function assertStrictHtml84KrrReceipt(
  reportPathValue: string,
  reportSha256: string,
  expected: Html84ConditionIdentity,
): { capturePath: string; captureSha256: string; state: JsonValue; executionNonce: string } {
  const reportPath = strictPath(reportPathValue, "KRR raw condition report");
  if (sha256File(reportPath) !== reportSha256)
    throw new Error("KRR raw condition report SHA differs");
  const report = strictRecord(
    JSON.parse(fs.readFileSync(reportPath, "utf8")),
    "KRR raw condition report",
  );
  const nonce = strictText(report.executionNonce, "KRR execution nonce");
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(nonce))
    throw new Error("KRR execution nonce is not a UUID v4");
  const capture = readKrrDynamicCapture(reportPath, {
    ...expected,
    nonce,
  });
  if (capture.status !== "observed")
    throw new Error(`KRR raw condition is unknown: ${expected.conditionId}`);
  return {
    capturePath: capture.capturePath,
    captureSha256: capture.captureSha256,
    state: capture.stateValue,
    executionNonce: capture.executionNonce,
  };
}
