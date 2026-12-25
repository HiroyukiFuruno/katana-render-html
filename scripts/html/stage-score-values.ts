import type { JsonValue } from "./dynamic-state";
import type { StageViewport } from "./stage-score-types";

export function viewportKey(viewport: StageViewport): string {
  return `${viewport.width}x${viewport.height}@${viewport.scale}`;
}
export function record(value: JsonValue | undefined): value is { [key: string]: JsonValue } {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
export function text(value: JsonValue | undefined, name: string): string {
  if (typeof value !== "string" || value.length === 0) throw new Error(`invalid ${name}`);
  return value;
}
export function sha(value: JsonValue | undefined, name: string): string {
  const result = text(value, name);
  if (!/^[a-f0-9]{64}$/i.test(result)) throw new Error(`invalid ${name}`);
  return result;
}
export function finite(value: JsonValue | undefined, name: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) throw new Error(`invalid ${name}`);
  return value;
}
export function positiveNumber(value: JsonValue | undefined, name: string): number {
  const result = finite(value, name);
  if (result <= 0) throw new Error(`invalid ${name}`);
  return result;
}
export function score(value: JsonValue | undefined): number {
  const result = finite(value, "score");
  if (result < 0 || result > 100) throw new Error("invalid score");
  return result;
}
export function positive(value: number): boolean {
  return Number.isFinite(value) && value > 0;
}
