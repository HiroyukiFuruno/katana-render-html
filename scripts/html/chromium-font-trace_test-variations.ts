import type { ScalerCase, ScalerFixture } from "./chromium-font-trace_test-scaler-fixture";

export function variationCases({
  mutateActual,
  valid,
  axis,
  mutateVariable,
  mutateScaler,
  variable,
  coordinate,
}: ScalerFixture): ScalerCase[] {
  return [
    {
      name: "static-fvar-inconsistent",
      events: mutateActual(valid, (actual) => ({ ...actual, axes: [axis] })),
      code: "observer-scaler-static-fvar-inconsistent",
    },
    {
      name: "inventory-unavailable",
      events: mutateVariable(
        (actual) => ({ ...actual, axisInventoryAvailable: false }),
        (position) => position,
      ),
      code: "observer-scaler-fvar-inventory-unavailable",
    },
    {
      name: "position-unavailable",
      events: mutateScaler(variable, (args) => ({
        ...args,
        skiaVariationPosition: JSON.stringify({ available: false }),
      })),
      code: "observer-scaler-skia-position-unavailable",
    },
    {
      name: "axis-count-mismatch",
      events: mutateVariable(
        (actual) => actual,
        (position) => ({ ...position, axisCount: 0 }),
      ),
      code: "observer-scaler-axis-count-mismatch",
    },
    {
      name: "coordinate-length-mismatch",
      events: mutateVariable(
        (actual) => actual,
        (position) => {
          const { coordinates: _coordinates, ...withoutCoordinates } = position;
          return withoutCoordinates;
        },
      ),
      code: "observer-scaler-coordinate-length-mismatch",
    },
    {
      name: "invalid-axis",
      events: mutateVariable(
        (actual) => ({ ...actual, axes: [{ ...axis, minimum: 901 }] }),
        (position) => position,
      ),
      code: "observer-scaler-invalid-axis",
    },
    {
      name: "duplicate-axis",
      events: mutateVariable(
        (actual) => ({ ...actual, axes: [axis, axis] }),
        (position) => ({ ...position, axisCount: 2, coordinates: [coordinate, coordinate] }),
      ),
      code: "observer-scaler-duplicate-axis",
    },
    {
      name: "missing-coordinate",
      events: mutateVariable(
        (actual) => ({ ...actual, axes: [axis, { ...axis, identifier: 1196445524 }] }),
        (position) => ({ ...position, axisCount: 2, coordinates: [coordinate] }),
      ),
      code: "observer-scaler-missing-coordinate",
    },
    {
      name: "excess-coordinate",
      events: mutateVariable(
        (actual) => actual,
        (position) => ({
          ...position,
          coordinates: [coordinate, { identifier: 1196445524, value: 700 }],
        }),
      ),
      code: "observer-scaler-excess-coordinate",
    },
    {
      name: "duplicate-coordinate",
      events: mutateVariable(
        (actual) => ({ ...actual, axes: [axis, { ...axis, identifier: 1196445524 }] }),
        (position) => ({ ...position, axisCount: 2, coordinates: [coordinate, coordinate] }),
      ),
      code: "observer-scaler-duplicate-coordinate",
    },
    {
      name: "out-of-range-coordinate",
      events: mutateVariable(
        (actual) => actual,
        (position) => ({ ...position, coordinates: [{ ...coordinate, value: 901 }] }),
      ),
      code: "observer-scaler-out-of-range-coordinate",
    },
  ];
}
