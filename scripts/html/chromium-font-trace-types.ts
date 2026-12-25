import { z } from "zod";

export const TRACE_CATEGORY = "katana.font-observer";
export const SHA256 = /^[0-9a-f]{64}$/;

export const traceEventSchema = z
  .object({
    cat: z.literal(TRACE_CATEGORY),
    name: z.enum(["retained-paint", "strike-cache", "scaler-font"]),
    pid: z.number().int().positive(),
    args: z.record(z.string(), z.unknown()),
  })
  .passthrough();
export const traceSchema = z.object({ traceEvents: z.array(z.unknown()) }).passthrough();

export type EventArgs = z.infer<typeof traceEventSchema>["args"];
export type ProcessRole = "renderer" | "gpu";
export type FontAxis = { identifier: number; minimum: number; maximum: number };
export type FontCoordinate = { identifier: number; value: number };

const axisSchema = z
  .object({
    identifier: z.number().int(),
    minimum: z.number().finite(),
    maximum: z.number().finite(),
  })
  .passthrough();
const coordinateSchema = z
  .object({ identifier: z.number().int(), value: z.number().finite() })
  .strict();
export const actualFontSchema = z
  .object({
    postScriptName: z.string().min(1),
    physicalFileSHA256: z.string().regex(SHA256),
    physicalFileAvailable: z.literal(true),
    physicalFaceBindingStatus: z.literal("observed:unique-table-match"),
    physicalFaceTtcIndex: z.number().int().nonnegative(),
    physicalFaceFvarTablePresent: z.boolean(),
    axes: z.array(axisSchema),
    descriptorURL: z.string().min(1),
    axisInventoryAvailable: z.boolean().optional(),
  })
  .passthrough();
export const coreTextCoordinatesSchema = z
  .object({
    axisInventoryRawCount: z.number().int().nonnegative().optional(),
    invalidAxisCount: z.number().int().nonnegative().optional(),
    coordinateDictionaryAvailable: z.boolean().optional(),
    coordinateDictionaryRawCount: z.number().int().nonnegative().optional(),
    invalidCoordinateCount: z.number().int().nonnegative().optional(),
    coordinatesAvailable: z.boolean().optional(),
    coordinatesStatus: z.string().optional(),
    coordinatesSource: z.string().optional(),
    coordinates: z.array(coordinateSchema).optional(),
  })
  .passthrough();
export const variationPositionSchema = z
  .object({
    available: z.boolean(),
    coordinates: z.array(coordinateSchema).optional(),
    axisCount: z.number().int().nonnegative().optional(),
  })
  .passthrough();

export type ChromiumFontTraceOptions = {
  tracePath: string;
  traceSha256: string;
  sessionId: string;
};

export type ChromiumFontInstance = {
  processId: number;
  processRole: ProcessRole;
  physicalFileSHA256: string;
  physicalFilePath?: string;
  physicalFaceTtcIndex: number;
  postScriptName: string;
  fvarTablePresent: boolean;
  axes: readonly FontAxis[];
  coordinates: readonly FontCoordinate[];
  paintSerials: readonly number[];
  join: {
    retainedPaintCount: number;
    strikeCacheCount: number;
    scalerFontCount: number;
  };
};

export type ChromiumFontTrace = {
  traceSha256: string;
  sessionId: string;
  instances: readonly ChromiumFontInstance[];
};

export type FontIdentity = Omit<ChromiumFontInstance, "paintSerials" | "join">;

export const OBSERVER_SCALER_REJECTION_CODES = [
  "observer-scaler-no-event",
  "observer-scaler-conflicting-descriptor",
  "observer-scaler-font-name-invalid",
  "observer-scaler-physical-file-identity-invalid",
  "observer-scaler-physical-face-binding-invalid",
  "observer-scaler-physical-face-metadata-invalid",
  "observer-scaler-axis-inventory-invalid",
  "observer-scaler-invalid-font-schema",
  "observer-scaler-invalid-variation-schema",
  "observer-scaler-missing-descriptor-path",
  "observer-scaler-file-uri-needs-normalization",
  "observer-scaler-unavailable-absolute-file",
  "observer-scaler-file-read-failed",
  "observer-scaler-file-digest-mismatch",
  "observer-scaler-static-fvar-inconsistent",
  "observer-scaler-fvar-inventory-unavailable",
  "observer-scaler-skia-position-unavailable",
  "observer-scaler-axis-count-mismatch",
  "observer-scaler-coordinate-length-mismatch",
  "observer-scaler-invalid-axis",
  "observer-scaler-duplicate-axis",
  "observer-scaler-missing-coordinate",
  "observer-scaler-excess-coordinate",
  "observer-scaler-duplicate-coordinate",
  "observer-scaler-out-of-range-coordinate",
  "observer-scaler-skia-position-contradictory",
  "observer-scaler-coretext-coordinates-origin-invalid",
  "observer-scaler-coretext-coordinates-incomplete",
  "observer-scaler-coretext-coordinates-count-invalid",
] as const;

export type ScalerRejectionToken = (typeof OBSERVER_SCALER_REJECTION_CODES)[number];

export type ParsedFontIdentity =
  | { identity: FontIdentity; rejection?: undefined }
  | { identity?: undefined; rejection: ScalerRejectionToken };
