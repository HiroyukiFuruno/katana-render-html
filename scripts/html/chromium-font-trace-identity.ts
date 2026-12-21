import fs from "node:fs";
import path from "node:path";
import type { z } from "zod";
import type { ChromiumFontFileValidation } from "./chromium-font-trace-files";
import { parseDescriptor, parseJsonValue, stringArg } from "./chromium-font-trace-parse";
import {
  actualFontSchema,
  type EventArgs,
  type FontAxis,
  type FontCoordinate,
  type FontIdentity,
  type ParsedFontIdentity,
  type ProcessRole,
  type ScalerRejectionToken,
  variationPositionSchema,
} from "./chromium-font-trace-types";
import { validateStatic, validateVariable } from "./chromium-font-trace-variation";

export const identityKey = (instance: FontIdentity): string =>
  JSON.stringify([
    instance.processId,
    instance.processRole,
    instance.physicalFileSHA256,
    instance.physicalFaceTtcIndex,
    instance.axes,
    instance.coordinates,
  ]);

function hasMissingDescriptorPath(actual: unknown): boolean {
  if (typeof actual !== "object" || actual === null || Array.isArray(actual)) return true;
  const descriptorURL = (actual as Record<string, unknown>).descriptorURL;
  return typeof descriptorURL !== "string" || descriptorURL.length === 0;
}

function descriptorPathRejection(
  descriptorURL: string,
  physicalFileSha256: string,
  files: ChromiumFontFileValidation,
): ScalerRejectionToken | undefined {
  if (!fs.existsSync(descriptorURL)) {
    if (descriptorURL.startsWith("file:")) return "observer-scaler-file-uri-needs-normalization";
    if (path.isAbsolute(descriptorURL)) return "observer-scaler-unavailable-absolute-file";
    return "observer-scaler-missing-descriptor-path";
  }
  try {
    const digest = files.readDigest(descriptorURL);
    return digest === physicalFileSha256 ? undefined : "observer-scaler-file-digest-mismatch";
  } catch {
    throw new Error("observer-scaler-file-read-failed");
  }
}

function canonicalPhysicalFilePath(descriptorURL: string): string | undefined {
  if (!path.isAbsolute(descriptorURL)) return undefined;
  try {
    const canonical = fs.realpathSync(descriptorURL);
    return path.isAbsolute(canonical) && fs.statSync(canonical).isFile() ? canonical : undefined;
  } catch {
    return undefined;
  }
}

function actualFontRejection(actual: unknown, error: z.ZodError): ScalerRejectionToken {
  if (hasMissingDescriptorPath(actual)) return "observer-scaler-missing-descriptor-path";
  const fields = new Set(error.issues.map((issue) => issue.path[0]));
  if (fields.has("physicalFileSHA256") || fields.has("physicalFileAvailable"))
    return "observer-scaler-physical-file-identity-invalid";
  if (fields.has("physicalFaceBindingStatus"))
    return "observer-scaler-physical-face-binding-invalid";
  if (fields.has("physicalFaceTtcIndex") || fields.has("physicalFaceFvarTablePresent"))
    return "observer-scaler-physical-face-metadata-invalid";
  if (fields.has("postScriptName")) return "observer-scaler-font-name-invalid";
  if (fields.has("axes") || fields.has("axisInventoryAvailable"))
    return "observer-scaler-axis-inventory-invalid";
  return "observer-scaler-invalid-font-schema";
}

export function parseFontIdentity(
  args: EventArgs,
  files: ChromiumFontFileValidation,
): ParsedFontIdentity {
  const actualValue = parseJsonValue(stringArg(args, "actualFont"));
  const actualResult = actualFontSchema.safeParse(actualValue);
  const positionResult = variationPositionSchema.safeParse(
    parseJsonValue(stringArg(args, "skiaVariationPosition")),
  );
  const descriptor = parseDescriptor(args);
  if (!actualResult.success)
    return { rejection: actualFontRejection(actualValue, actualResult.error) };
  if (!positionResult.success) return { rejection: "observer-scaler-invalid-variation-schema" };
  if (descriptor === undefined) return { rejection: "observer-scaler-invalid-font-schema" };
  const actual = actualResult.data;
  const position = positionResult.data;
  const pathRejection = descriptorPathRejection(
    actual.descriptorURL,
    actual.physicalFileSHA256,
    files,
  );
  if (pathRejection !== undefined) return { rejection: pathRejection };
  let axes: FontAxis[] = [];
  let coordinates: FontCoordinate[] = [];
  if (!validateStatic(actual, position)) {
    const variable = validateVariable(actual, actualValue, position);
    if (typeof variable === "string") return { rejection: variable };
    axes = variable.axes;
    coordinates = variable.coordinates;
  }
  const physicalFilePath = canonicalPhysicalFilePath(actual.descriptorURL);
  return {
    identity: {
      processId: args.processId as number,
      processRole: args.processRole as ProcessRole,
      physicalFileSHA256: actual.physicalFileSHA256,
      ...(physicalFilePath === undefined ? {} : { physicalFilePath }),
      physicalFaceTtcIndex: actual.physicalFaceTtcIndex,
      postScriptName: actual.postScriptName,
      fvarTablePresent: actual.physicalFaceFvarTablePresent === true,
      axes,
      coordinates,
    },
  };
}
