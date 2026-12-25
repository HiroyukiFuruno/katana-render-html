import type { ScalerCase, ScalerFixture } from "./chromium-font-trace_test-scaler-fixture";

export function coreTextCases({
  mutateActual,
  completeCoreText,
  mutateScaler,
  coordinate,
}: ScalerFixture): ScalerCase[] {
  return [
    {
      name: "incomplete-coretext",
      events: mutateActual(completeCoreText, (actual) => ({
        ...actual,
        coordinatesAvailable: false,
      })),
      code: "observer-scaler-coretext-coordinates-incomplete",
    },
    {
      name: "empty-axis-coretext",
      events: mutateActual(completeCoreText, (actual) => ({
        ...actual,
        axes: [],
        axisInventoryRawCount: 0,
        coordinateDictionaryRawCount: 0,
        coordinates: [],
      })),
      code: "observer-scaler-coretext-coordinates-incomplete",
    },
    {
      name: "spoofed-coretext",
      events: mutateActual(completeCoreText, (actual) => ({
        ...actual,
        coordinatesSource: "spoofed",
      })),
      code: "observer-scaler-coretext-coordinates-origin-invalid",
    },
    {
      name: "improper-coretext-count",
      events: mutateActual(completeCoreText, (actual) => ({
        ...actual,
        coordinateDictionaryRawCount: 0,
      })),
      code: "observer-scaler-coretext-coordinates-count-invalid",
    },
    {
      name: "conflicting-skia-position",
      events: mutateScaler(completeCoreText, (args) => ({
        ...args,
        skiaVariationPosition: JSON.stringify({
          available: false,
          axisCount: 1,
          coordinates: [coordinate],
        }),
      })),
      code: "observer-scaler-skia-position-contradictory",
    },
  ];
}
