import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { buildJoinedStaticFontTrace } from "./chromium-font-test-support";

export const sessionId = "fixture-session";
export const processId = 42;

export function event(
  name: string,
  args: Record<string, unknown>,
  pid = processId,
): Record<string, unknown> {
  return {
    cat: "katana.font-observer",
    name,
    pid,
    args: { observerSessionId: sessionId, processId: pid, processRole: "renderer", ...args },
  };
}

export function joinFixture(root: string) {
  const fontPath = path.join(root, "font.bin");
  const fontBytes = Buffer.from("fixture-font-bytes");
  fs.writeFileSync(fontPath, fontBytes);
  const physicalSha = createHash("sha256").update(fontBytes).digest("hex");
  const descriptorSha = "a".repeat(64);
  const base = {
    actualFont: JSON.stringify({
      postScriptName: "Fixture-Regular",
      physicalFileSHA256: physicalSha,
      physicalFileAvailable: true,
      physicalFaceBindingStatus: "observed:unique-table-match",
      physicalFaceTtcIndex: 0,
      physicalFaceFvarTablePresent: false,
      axes: [],
      descriptorURL: fontPath,
    }),
    skiaVariationPosition: JSON.stringify({ available: false, coordinates: [] }),
    descriptorSHA256: descriptorSha,
    descriptorLength: fontBytes.length,
  };
  const variableBase = {
    ...base,
    actualFont: JSON.stringify({
      ...JSON.parse(base.actualFont as string),
      postScriptName: "Fixture-Variable",
      physicalFaceFvarTablePresent: true,
      axisInventoryAvailable: true,
      axes: [{ identifier: 1196445523, minimum: 100, maximum: 900 }],
    }),
    skiaVariationPosition: JSON.stringify({
      available: true,
      axisCount: 1,
      coordinates: [{ identifier: 1196445523, value: 700 }],
    }),
  };
  const valid = buildJoinedStaticFontTrace({
    sessionId,
    processId,
    physicalFilePath: fontPath,
    physicalFileSha256: physicalSha,
    descriptorSha256: descriptorSha,
    descriptorLength: fontBytes.length,
  }).events;
  const variableValid = valid.map((item) =>
    item.name === "scaler-font"
      ? { ...item, args: { ...(item.args as Record<string, unknown>), ...variableBase } }
      : item,
  );
  const variableDuplicateAxis = variableValid.map((item) =>
    item.name === "scaler-font"
      ? {
          ...item,
          args: {
            ...(item.args as Record<string, unknown>),
            actualFont: JSON.stringify({
              ...JSON.parse(variableBase.actualFont),
              axes: [
                { identifier: 1196445523, minimum: 100, maximum: 900 },
                { identifier: 1196445523, minimum: 100, maximum: 900 },
              ],
            }),
          },
        }
      : item,
  );
  const staticMissingCoordinates = valid.map((item) =>
    item.name === "scaler-font"
      ? {
          ...item,
          args: {
            ...(item.args as Record<string, unknown>),
            skiaVariationPosition: JSON.stringify({ available: false }),
          },
        }
      : item,
  );
  const relativePath = path.relative(process.cwd(), fontPath);
  const relativePathValid = valid.map((item) =>
    item.name === "scaler-font"
      ? {
          ...item,
          args: {
            ...(item.args as Record<string, unknown>),
            actualFont: JSON.stringify({
              ...(JSON.parse(base.actualFont as string) as Record<string, unknown>),
              descriptorURL: relativePath,
            }),
          },
        }
      : item,
  );
  const unknownFvar = valid.map((item) =>
    item.name === "scaler-font"
      ? {
          ...item,
          args: {
            ...(item.args as Record<string, unknown>),
            actualFont: JSON.stringify(
              Object.fromEntries(
                Object.entries(JSON.parse(base.actualFont)).filter(
                  ([key]) => key !== "physicalFaceFvarTablePresent",
                ),
              ),
            ),
          },
        }
      : item,
  );
  return {
    fontPath,
    fontBytes,
    physicalSha,
    valid,
    base,
    variableValid,
    variableDuplicateAxis,
    staticMissingCoordinates,
    relativePathValid,
    unknownFvar,
  };
}
