import fs from "node:fs";
import path from "node:path";
import { validateFontProvenance } from "./coretext-font-provenance";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { finite, positiveNumber, record } from "./stage-score-values";

export function assertStrictReceiptResourceProvenance(value: JsonValue | undefined): void {
  const inventory = strictRecord(value, "resource provenance");
  assertOnlyStrictKeys(inventory, ["inventoryComplete", "requests"], "resource inventory");
  if (inventory.inventoryComplete !== true) throw new Error("resource inventory is incomplete");
  const requests = strictArray(inventory.requests, "resource requests");
  for (const request of requests) {
    assertOnlyStrictKeys(request, ["url", "bodyPath", "bytesSha256", "loaded"], "resource request");
    const bodyPath = strictPath(
      strictText(request.bodyPath, "resource body path"),
      "resource body",
    );
    if (
      strictText(request.url, "resource URL").length === 0 ||
      request.loaded !== true ||
      sha256File(bodyPath) !== strictText(request.bytesSha256, "resource body SHA")
    )
      throw new Error("resource body identity is not physically verified");
  }
}

export function assertStrictReceiptFontProvenance(value: JsonValue | undefined): void {
  const faces = validateFontProvenance(value);
  for (const face of faces) {
    strictPath(face.filePath, "font file");
    if (face.scope === "node" && positiveNumber(face.selectedNodeId, "selected font node") <= 0)
      throw new Error("selected font node identity is invalid");
  }
}

export function assertOnlyStrictKeys(
  value: { [key: string]: JsonValue },
  keys: string[],
  name: string,
): void {
  const unknown = Object.keys(value).filter((key) => !keys.includes(key));
  if (unknown.length > 0) throw new Error(`unknown ${name} fields: ${unknown.join(", ")}`);
}

export function assertReportedScore(
  image: { [key: string]: JsonValue },
  rmse: number,
  mae: number,
): void {
  const reportedRmse = finite(image.rmseScore, "reported RMSE score");
  const reportedMae = finite(image.maeScore, "reported MAE score");
  if (Math.abs(reportedRmse - rmse) > 1e-9 || Math.abs(reportedMae - mae) > 1e-9)
    throw new Error(
      `reported score differs from PNG recomputation: ${strictText(image.key, "image key")}`,
    );
}

export function strictPath(value: JsonValue | undefined, name: string): string {
  const file = path.resolve(strictText(value, name));
  if (!fs.existsSync(file) || fs.lstatSync(file).isSymbolicLink() || hasSymlinkAncestor(file))
    throw new Error(`${name} is missing or symlinked: ${file}`);
  return file;
}

function hasSymlinkAncestor(file: string): boolean {
  let current = path.dirname(file);
  while (current !== path.dirname(current)) {
    if (fs.existsSync(current) && fs.lstatSync(current).isSymbolicLink()) return true;
    current = path.dirname(current);
  }
  return false;
}

export function strictJsonValue(value: JsonValue | undefined, name: string): JsonValue {
  if (value === undefined) throw new Error(`missing ${name}`);
  return value;
}

export function strictRecord(
  value: JsonValue | undefined,
  name: string,
): { [key: string]: JsonValue } {
  if (!record(value)) throw new Error(`invalid ${name}`);
  return value;
}

export function strictArray(
  value: JsonValue | undefined,
  name: string,
): Array<{ [key: string]: JsonValue }> {
  if (!Array.isArray(value) || value.some((item) => !record(item)))
    throw new Error(`invalid ${name}`);
  return value as Array<{ [key: string]: JsonValue }>;
}

export function strictText(value: JsonValue | undefined, name: string): string {
  if (typeof value !== "string" || value.length === 0) throw new Error(`invalid ${name}`);
  return value;
}
