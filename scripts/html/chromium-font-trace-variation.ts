import type { z } from "zod";
import {
  type actualFontSchema,
  coreTextCoordinatesSchema,
  type FontAxis,
  type FontCoordinate,
  type ScalerRejectionToken,
  type variationPositionSchema,
} from "./chromium-font-trace-types";

export function validateStatic(
  actual: z.infer<typeof actualFontSchema>,
  position: z.infer<typeof variationPositionSchema>,
): boolean {
  return (
    actual.physicalFaceFvarTablePresent === false &&
    actual.axes.length === 0 &&
    (position.coordinates === undefined || position.coordinates.length === 0) &&
    position.available === false
  );
}

type ValidatedVariation = { axes: FontAxis[]; coordinates: FontCoordinate[] };

type ActualFont = z.infer<typeof actualFontSchema>;

function hasCoreTextCoordinateFields(value: unknown): boolean {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  return [
    "coordinatesAvailable",
    "coordinatesStatus",
    "coordinatesSource",
    "coordinateDictionaryAvailable",
    "coordinateDictionaryRawCount",
    "invalidCoordinateCount",
    "axisInventoryRawCount",
    "invalidAxisCount",
    "coordinates",
  ].some((field) => field in value);
}

function directCoreTextCoordinates(
  actual: ActualFont,
  actualValue: unknown,
  position: z.infer<typeof variationPositionSchema>,
): FontCoordinate[] | ScalerRejectionToken | undefined {
  if (position.coordinates !== undefined || position.axisCount !== undefined)
    return "observer-scaler-skia-position-contradictory";
  if (!hasCoreTextCoordinateFields(actualValue)) return undefined;
  const directResult = coreTextCoordinatesSchema.safeParse(actualValue);
  if (!directResult.success) return "observer-scaler-coretext-coordinates-incomplete";
  const direct = directResult.data;
  if (direct.coordinatesSource !== "CoreText.CTFontCopyVariation(raw-sparse)")
    return "observer-scaler-coretext-coordinates-origin-invalid";
  if (
    actual.axes.length === 0 ||
    direct.coordinatesAvailable !== true ||
    direct.coordinatesStatus !== "observed:complete-coordinate-dictionary" ||
    direct.coordinateDictionaryAvailable !== true ||
    direct.invalidAxisCount !== 0 ||
    direct.invalidCoordinateCount !== 0 ||
    direct.coordinates === undefined
  )
    return "observer-scaler-coretext-coordinates-incomplete";
  if (
    direct.axisInventoryRawCount !== actual.axes.length ||
    direct.coordinateDictionaryRawCount !== actual.axes.length ||
    direct.coordinates.length !== actual.axes.length
  )
    return "observer-scaler-coretext-coordinates-count-invalid";
  return direct.coordinates;
}

function validateVariablePosition(
  position: z.infer<typeof variationPositionSchema>,
  axisCount: number,
): FontCoordinate[] | ScalerRejectionToken {
  if (position.available !== true) return "observer-scaler-skia-position-unavailable";
  if (position.axisCount !== axisCount) return "observer-scaler-axis-count-mismatch";
  if (position.coordinates === undefined) return "observer-scaler-coordinate-length-mismatch";
  if (position.coordinates.length < axisCount) return "observer-scaler-missing-coordinate";
  if (position.coordinates.length > axisCount) return "observer-scaler-excess-coordinate";
  return position.coordinates;
}

function validateVariableAxes(axesValue: readonly FontAxis[]): FontAxis[] | ScalerRejectionToken {
  const ids = new Set<number>();
  const axes: FontAxis[] = [];
  for (const axis of axesValue) {
    if (axis.minimum > axis.maximum) return "observer-scaler-invalid-axis";
    if (ids.has(axis.identifier)) return "observer-scaler-duplicate-axis";
    ids.add(axis.identifier);
    axes.push(axis);
  }
  return axes;
}

function validateVariableCoordinates(
  axes: readonly FontAxis[],
  coordinatesValue: readonly FontCoordinate[],
): FontCoordinate[] | ScalerRejectionToken {
  const seen = new Set<number>();
  const coordinates: FontCoordinate[] = [];
  for (const coordinate of coordinatesValue) {
    const axis = axes.find((item) => item.identifier === coordinate.identifier);
    if (axis === undefined) return "observer-scaler-excess-coordinate";
    if (seen.has(coordinate.identifier)) return "observer-scaler-duplicate-coordinate";
    if (coordinate.value < axis.minimum || coordinate.value > axis.maximum)
      return "observer-scaler-out-of-range-coordinate";
    seen.add(coordinate.identifier);
    coordinates.push(coordinate);
  }
  return seen.size === axes.length ? coordinates : "observer-scaler-missing-coordinate";
}

export function validateVariable(
  actual: ActualFont,
  actualValue: unknown,
  position: z.infer<typeof variationPositionSchema>,
): ValidatedVariation | ScalerRejectionToken {
  if (actual.physicalFaceFvarTablePresent !== true)
    return "observer-scaler-static-fvar-inconsistent";
  if (actual.axisInventoryAvailable !== true) return "observer-scaler-fvar-inventory-unavailable";
  if (position.available === false) {
    const directCoordinates = directCoreTextCoordinates(actual, actualValue, position);
    if (typeof directCoordinates === "string") return directCoordinates;
    if (directCoordinates === undefined) return "observer-scaler-skia-position-unavailable";
    const axes = validateVariableAxes(actual.axes);
    if (typeof axes === "string") return axes;
    const coordinates = validateVariableCoordinates(axes, directCoordinates);
    return typeof coordinates === "string" ? coordinates : { axes, coordinates };
  }
  const coordinates = validateVariablePosition(position, actual.axes.length);
  if (typeof coordinates === "string") return coordinates;
  const axes = validateVariableAxes(actual.axes);
  if (typeof axes === "string") return axes;
  const validatedCoordinates = validateVariableCoordinates(axes, coordinates);
  return typeof validatedCoordinates === "string"
    ? validatedCoordinates
    : { axes, coordinates: validatedCoordinates };
}
