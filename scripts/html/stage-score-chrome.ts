import fs from "node:fs";
import path from "node:path";
import { readChromiumFontBinding } from "./chromium-font-binding";
import { ChromiumFontFileValidation } from "./chromium-font-trace";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { sameViewport } from "./stage-score-evidence";
import {
  assertOnlyStrictKeys,
  assertStrictReceiptFontProvenance,
  assertStrictReceiptResourceProvenance,
  strictJsonValue,
  strictPath,
  strictRecord,
  strictText,
} from "./stage-score-provenance";
import type { Html84ConditionIdentity } from "./stage-score-types";

export class ChromeEvidenceValidation {
  readonly #executables = new Map<string, { stamp: string; digest: string }>();
  readonly fontFiles = new ChromiumFontFileValidation();

  verifyExecutable(file: string, expected: string): void {
    const stamp = executableStamp(file);
    const previous = this.#executables.get(file);
    if (previous && previous.stamp !== stamp)
      throw new Error("Chrome executable changed during receipt validation");
    const digest = previous?.digest ?? sha256File(file);
    if (executableStamp(file) !== stamp)
      throw new Error("Chrome executable changed during receipt validation");
    if (digest !== expected) throw new Error("Chrome executable byte SHA differs");
    this.#executables.set(file, { stamp, digest });
  }

  verifyUnchanged(): void {
    for (const [file, { stamp }] of this.#executables) {
      if (executableStamp(file) !== stamp)
        throw new Error("Chrome executable changed during receipt validation");
    }
    this.fontFiles.verifyUnchanged();
  }
}

function executableStamp(file: string): string {
  if (!path.isAbsolute(file) || fs.realpathSync(file) !== file)
    throw new Error("Chrome executable path is not canonical");
  const stat = fs.lstatSync(file, { bigint: true });
  if (!stat.isFile()) throw new Error("Chrome executable is not a regular file");
  return [stat.dev, stat.ino, stat.mode, stat.size, stat.mtimeNs, stat.ctimeNs].join(",");
}

export function assertStrictHtml84ChromeReceipt(
  receiptPathValue: string,
  receiptSha256: string,
  expected: Html84ConditionIdentity,
  evidence = new ChromeEvidenceValidation(),
): { capturePath: string; captureSha256: string; state: JsonValue } {
  const receiptPath = strictPath(receiptPathValue, "independent Chrome raw receipt");
  if (sha256File(receiptPath) !== receiptSha256) throw new Error("Chrome raw receipt SHA differs");
  const receipt = strictRecord(
    JSON.parse(fs.readFileSync(receiptPath, "utf8")),
    "Chrome raw receipt",
  );
  assertOnlyStrictKeys(
    receipt,
    [
      "schema",
      "status",
      "conditionId",
      "caseId",
      "boundaryState",
      "operationKind",
      "sourceSha256",
      "binarySha256",
      "viewport",
      "browserExecutablePath",
      "browserExecutableSha256",
      "capturePath",
      "captureSha256",
      "fontReadiness",
      "state",
      "boundary",
      "resourceProvenance",
      "fontProvenance",
      "traceBinding",
      "unknownReason",
    ],
    "Chrome raw receipt",
  );
  if (
    receipt.schema !== "krr-html84-chrome-condition-v1" ||
    receipt.status !== "observed" ||
    receipt.conditionId !== expected.conditionId ||
    receipt.caseId !== expected.caseId ||
    receipt.boundaryState !== expected.state ||
    receipt.operationKind !== expected.operationKind ||
    receipt.sourceSha256 !== expected.sourceSha256 ||
    receipt.binarySha256 !== expected.binarySha256 ||
    !sameViewport(receipt.viewport, expected.viewport as unknown as JsonValue)
  )
    throw new Error(`Independent Chrome raw receipt identity differs: ${expected.conditionId}`);
  const fontReadiness = strictRecord(receipt.fontReadiness, "Chrome font readiness");
  assertOnlyStrictKeys(fontReadiness, ["status"], "Chrome font readiness");
  if (fontReadiness.status !== "loaded") throw new Error("Chrome fonts are not ready");
  const browserPath = strictPath(
    strictText(receipt.browserExecutablePath, "Chrome executable"),
    "Chrome executable",
  );
  evidence.verifyExecutable(
    browserPath,
    strictText(receipt.browserExecutableSha256, "Chrome executable SHA"),
  );
  assertStrictReceiptResourceProvenance(receipt.resourceProvenance);
  assertStrictReceiptFontProvenance(receipt.fontProvenance);
  const capturePath = strictPath(
    strictText(receipt.capturePath, "Chrome capture PNG"),
    "Chrome capture PNG",
  );
  const captureSha256 = strictText(receipt.captureSha256, "Chrome capture SHA");
  if (sha256File(capturePath) !== captureSha256) throw new Error("Chrome capture PNG SHA differs");
  if (receipt.traceBinding !== undefined)
    readChromiumFontBinding(
      receipt.traceBinding,
      {
        conditionId: expected.conditionId,
        sourceSha256: expected.sourceSha256,
        viewport: expected.viewport,
        browserExecutablePath: browserPath,
        browserExecutableSha256: strictText(
          receipt.browserExecutableSha256,
          "Chrome executable SHA",
        ),
        capturePath,
        captureSha256,
      },
      (file, digest) => evidence.verifyExecutable(file, digest),
      evidence.fontFiles,
    );
  return {
    capturePath,
    captureSha256,
    state: strictJsonValue(receipt.state, "Chrome actual state"),
  };
}
