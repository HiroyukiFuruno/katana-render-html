import fs from "node:fs";
import type { z } from "zod";
import {
  type EventArgs,
  type ProcessRole,
  SHA256,
  TRACE_CATEGORY,
  traceEventSchema,
  traceSchema,
} from "./chromium-font-trace-types";

export const stringArg = (args: EventArgs, key: string): string | undefined => {
  const value = args[key];
  return typeof value === "string" ? value : undefined;
};

export const parseJsonValue = (text: string | undefined): unknown => {
  if (text === undefined) return undefined;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return undefined;
  }
};

const isProcessRole = (value: unknown): value is ProcessRole =>
  value === "renderer" || value === "gpu";

const finiteNumber = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);

export const parsePaintSerial = (args: EventArgs): number | undefined => {
  const value = args.paintSerial;
  return typeof value === "number" && Number.isInteger(value) && value >= 0 ? value : undefined;
};

export const parseDescriptor = (args: EventArgs): { sha: string; length: number } | undefined => {
  const sha = stringArg(args, "descriptorSHA256");
  const length = args.descriptorLength;
  return sha !== undefined &&
    SHA256.test(sha) &&
    typeof length === "number" &&
    Number.isInteger(length) &&
    length > 0
    ? { sha, length }
    : undefined;
};

export const parseTransform = (args: EventArgs): boolean => {
  const transform = parseJsonValue(stringArg(args, "transformRowMajor"));
  return Array.isArray(transform) && transform.length === 16 && transform.every(finiteNumber);
};

function parseSessionEvent(
  event: unknown,
  sessionId: string,
): z.infer<typeof traceEventSchema> | undefined {
  if (typeof event !== "object" || event === null || Array.isArray(event)) return undefined;
  const raw = event as Record<string, unknown>;
  if (raw.cat !== TRACE_CATEGORY) return undefined;
  const args = raw.args;
  if (typeof args !== "object" || args === null || Array.isArray(args))
    throw new Error("font observer event has no args object");
  if ((args as Record<string, unknown>).observerSessionId !== sessionId) return undefined;
  const parsed = traceEventSchema.safeParse(event);
  if (!parsed.success) throw new Error("font observer event schema mismatch");
  if (
    !isProcessRole(parsed.data.args.processRole) ||
    parsed.data.args.processId !== parsed.data.pid
  )
    throw new Error("font observer event process binding mismatch");
  return parsed.data;
}

export function readEvents(
  tracePath: string,
  sessionId: string,
): z.infer<typeof traceEventSchema>[] {
  const trace = traceSchema.parse(JSON.parse(fs.readFileSync(tracePath, "utf8")));
  return trace.traceEvents.flatMap((event) => {
    const parsed = parseSessionEvent(event, sessionId);
    return parsed === undefined ? [] : [parsed];
  });
}
