import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { buildJoinedStaticFontTrace } from "./chromium-font-test-support";
import { processId, sessionId } from "./chromium-font-trace_test-fixture";

export function scalerFixture(root: string) {
  const fontPath = path.join(root, "font.bin");
  const fontBytes = Buffer.from("fixture-font-bytes");
  fs.writeFileSync(fontPath, fontBytes);
  const physicalSha = createHash("sha256").update(fontBytes).digest("hex");
  const descriptorSha = "d".repeat(64);
  const valid = buildJoinedStaticFontTrace({
    sessionId,
    processId,
    physicalFilePath: fontPath,
    physicalFileSha256: physicalSha,
    descriptorSha256: descriptorSha,
    descriptorLength: fontBytes.length,
  }).events;
  const mutateScaler = (
    events: Record<string, unknown>[],
    mutation: (args: Record<string, unknown>) => Record<string, unknown>,
  ): Record<string, unknown>[] =>
    events.map((item) =>
      item.name === "scaler-font"
        ? { ...item, args: mutation(item.args as Record<string, unknown>) }
        : item,
    );
  const mutateActual = (
    events: Record<string, unknown>[],
    mutation: (actual: Record<string, unknown>) => Record<string, unknown>,
  ): Record<string, unknown>[] =>
    mutateScaler(events, (args) => ({
      ...args,
      actualFont: JSON.stringify(mutation(JSON.parse(args.actualFont as string))),
    }));
  const axis = { identifier: 1196445523, minimum: 100, maximum: 900 };
  const coordinate = { identifier: axis.identifier, value: 700 };
  const variable = mutateScaler(
    mutateActual(valid, (actual) => ({
      ...actual,
      physicalFaceFvarTablePresent: true,
      axisInventoryAvailable: true,
      axes: [axis],
    })),
    (args) => ({
      ...args,
      skiaVariationPosition: JSON.stringify({
        available: true,
        axisCount: 1,
        coordinates: [coordinate],
      }),
    }),
  );
  const mutateVariable = (
    actualMutation: (actual: Record<string, unknown>) => Record<string, unknown>,
    positionMutation: (position: Record<string, unknown>) => Record<string, unknown>,
  ): Record<string, unknown>[] =>
    mutateScaler(mutateActual(variable, actualMutation), (args) => ({
      ...args,
      skiaVariationPosition: JSON.stringify(
        positionMutation(JSON.parse(args.skiaVariationPosition as string)),
      ),
    }));
  const completeCoreText = mutateActual(
    mutateScaler(variable, (args) => ({
      ...args,
      skiaVariationPosition: JSON.stringify({ available: false }),
    })),
    (actual) => ({
      ...actual,
      axisInventoryRawCount: 1,
      invalidAxisCount: 0,
      coordinateDictionaryAvailable: true,
      coordinateDictionaryRawCount: 1,
      invalidCoordinateCount: 0,
      coordinatesAvailable: true,
      coordinatesStatus: "observed:complete-coordinate-dictionary",
      coordinatesSource: "CoreText.CTFontCopyVariation(raw-sparse)",
      coordinates: [coordinate],
    }),
  );
  const conflicting = [
    ...valid,
    ...mutateActual([valid[2] as Record<string, unknown>], (actual) => ({
      ...actual,
      physicalFaceTtcIndex: 1,
    })),
  ];
  return {
    fontPath,
    mutateActual,
    mutateScaler,
    mutateVariable,
    valid,
    variable,
    conflicting,
    completeCoreText,
    axis,
    coordinate,
  };
}
export type ScalerFixture = ReturnType<typeof scalerFixture>;
export type ScalerCase = {
  name: string;
  events: Record<string, unknown>[];
  ok?: boolean;
  code?: string;
};
