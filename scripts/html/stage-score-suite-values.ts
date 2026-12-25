import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import type { StageViewport } from "./stage-score";

export function assertExactConditionId(actual: string, expected: string, source: string): void {
  if (actual !== expected)
    throw new Error(`${source} condition id differs from exact tuple: ${actual}`);
}

export function tupleKey(caseId: string, state: string, viewport: StageViewport): string {
  return `${caseId}/${state}/${viewport.width}x${viewport.height}@${viewport.scale}`;
}

export function sameViewport(value: JsonValue | undefined, expected: StageViewport): boolean {
  const viewport = record(value, "image viewport");
  return (
    viewport.width === expected.width &&
    viewport.height === expected.height &&
    viewport.scale === expected.scale
  );
}

export function fsFile(value: string): boolean {
  return path.isAbsolute(value) && requireFile(value);
}

function requireFile(value: string): boolean {
  try {
    return fs.statSync(value).isFile() && !fs.lstatSync(value).isSymbolicLink();
  } catch {
    return false;
  }
}

export function record(value: JsonValue | undefined, name: string): { [key: string]: JsonValue } {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error(`invalid ${name}`);
  return value;
}

export function records(
  value: JsonValue | undefined,
  name: string,
): Array<{ [key: string]: JsonValue }> {
  if (!Array.isArray(value) || value.some((item) => !isRecord(item)))
    throw new Error(`invalid ${name}`);
  return value as Array<{ [key: string]: JsonValue }>;
}

function isRecord(value: JsonValue): value is { [key: string]: JsonValue } {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function required(value: JsonValue | undefined, name: string): JsonValue {
  if (value === undefined) throw new Error(`missing ${name}`);
  return value;
}

export function text(value: JsonValue | undefined, name: string): string {
  if (typeof value !== "string" || value.length === 0) throw new Error(`invalid ${name}`);
  return value;
}

export function sha(value: string): string {
  if (!/^[0-9a-f]{64}$/.test(value)) throw new Error("invalid SHA-256");
  return value;
}

export function positive(value: JsonValue | undefined, name: string): number {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0)
    throw new Error(`invalid ${name}`);
  return value;
}
