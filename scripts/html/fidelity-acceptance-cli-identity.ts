import { z } from "zod";
import {
  compareCatalogFontFaces,
  compareChromiumFontInstancesToLayoutRuns,
  type FontInstanceSetDifference,
} from "./catalog-font-equivalence";
import { readChromiumFontBinding } from "./chromium-font-binding";
import { assertChromeObserverFontFaceBindings } from "./chromium-observer-font-pins";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import {
  hasNoStringReasons,
  jsonRecord,
  jsonText,
  readPinnedJsonRecord,
  sameJson,
} from "./fidelity-acceptance-cli-files";
import type { CatalogFontProbeValidation } from "./fidelity-acceptance-cli-types";
import type { ChromeEvidenceValidation } from "./stage-score";
import { jsonResourceFiles, jsonSelectedFonts } from "./visual-state-fidelity";

function readFontReadiness(value: JsonValue | undefined): { status: "loaded" } {
  return z
    .object({ status: z.literal("loaded") })
    .strict()
    .parse(value);
}

export function assertFontIdentityRequestBinding(
  conditionId: string,
  capture: { [key: string]: JsonValue },
  requestCapture: { [key: string]: JsonValue },
  responseCapture: { [key: string]: JsonValue },
  probe: CatalogFontProbeValidation,
): void {
  const observationValue = capture.fontIdentityObservation;
  const resourceValue = capture.resourceProvenance;
  if (observationValue === undefined || resourceValue === undefined)
    throw new Error("font observation or resource provenance is missing");
  const observation = jsonRecord(observationValue, "font observation");
  const resources = jsonRecord(resourceValue, "resource provenance");
  readFontReadiness(capture.fontReadiness);
  if (
    capture.status !== "captured" ||
    capture.fontIdentityRequestConditionId !== conditionId ||
    capture.fontIdentityRequestPath !== probe.request.path ||
    capture.fontIdentityRequestSha256 !== probe.request.sha256 ||
    capture.fontIdentityRequestSizeBytes !== probe.request.size ||
    capture.fontIdentityResponsePath !== probe.response.path ||
    capture.fontIdentityResponseSha256 !== probe.response.sha256 ||
    capture.fontIdentityResponseSizeBytes !== probe.response.size ||
    observation.status !== "observed" ||
    resources.inventoryComplete !== true ||
    !hasNoStringReasons(capture.fontIdentityUnknownReasons) ||
    !hasNoStringReasons(observation.unknownReasons) ||
    !sameJson(requestCapture.selectedFonts, observation.selectedFonts) ||
    !sameJson(requestCapture.observerFaces ?? null, capture.observerFaces ?? null) ||
    !sameJson(
      requestCapture.resourceFiles,
      jsonResourceFiles(resources.requests) as unknown as JsonValue,
    ) ||
    jsonRecords(requestCapture.selectedFonts, "requested selected fonts").length !==
      jsonRecords(responseCapture.fontProvenance, "response font provenance").length ||
    responseCapture.status !== "resolved" ||
    !hasNoStringReasons(responseCapture.unknownReasons)
  )
    throw new Error("font identity request/response binding is not established");
}

export function compareFontIdentityReceipts(
  conditionId: string,
  capture: { [key: string]: JsonValue },
  requestCapture: { [key: string]: JsonValue },
  responseCapture: { [key: string]: JsonValue },
  reportInstanceDifference?: (difference: FontInstanceSetDifference) => void,
  evidence?: ChromeEvidenceValidation,
): string | null {
  const krr = readPinnedJsonRecord(
    jsonText(capture.krrReportPath, "KRR report path"),
    jsonText(capture.krrReportSha256, "KRR report SHA"),
  );
  const chrome = readPinnedJsonRecord(
    jsonText(capture.chromeReceiptPath, "Chrome receipt path"),
    jsonText(capture.chromeReceiptSha256, "Chrome receipt SHA"),
  );
  const captureReadiness = readFontReadiness(capture.fontReadiness);
  const chromeReadiness = readFontReadiness(chrome.fontReadiness);
  if (
    krr.conditionId !== conditionId ||
    chrome.conditionId !== conditionId ||
    chrome.status !== "observed" ||
    !sameJson(captureReadiness, chromeReadiness) ||
    !sameJson(chrome.resourceProvenance, capture.resourceProvenance) ||
    !sameJson(chrome.fontProvenance, responseCapture.fontProvenance)
  )
    throw new Error("font identity response differs from the strict Chrome receipt");
  const trace =
    chrome.traceBinding === undefined
      ? undefined
      : readChromiumFontBinding(
          chrome.traceBinding,
          {
            conditionId,
            sourceSha256: jsonText(capture.sourceSha256, "condition source SHA"),
            viewport: z
              .object({ width: z.number(), height: z.number(), scale: z.number() })
              .strict()
              .parse(chrome.viewport),
            browserExecutablePath: jsonText(chrome.browserExecutablePath, "Chrome executable"),
            browserExecutableSha256: jsonText(
              chrome.browserExecutableSha256,
              "Chrome executable SHA",
            ),
            capturePath: jsonText(chrome.capturePath, "Chrome capture"),
            captureSha256: jsonText(chrome.captureSha256, "Chrome capture SHA"),
          },
          evidence ? (file, digest) => evidence.verifyExecutable(file, digest) : undefined,
          evidence?.fontFiles,
        );
  assertChromeObserverFontFaceBindings(
    requestCapture.observerFaces,
    jsonSelectedFonts(requestCapture.selectedFonts),
    trace,
    jsonRecords(responseCapture.fontProvenance, "response font provenance"),
  );
  const comparison = trace
    ? compareChromiumFontInstancesToLayoutRuns(
        trace.instances,
        krr.fontProvenance,
        reportInstanceDifference,
      )
    : compareCatalogFontFaces(krr.fontProvenance, chrome.fontProvenance);
  return comparison.established
    ? null
    : (comparison.reason ?? "physical font equivalence is not established");
}
