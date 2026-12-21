import type { z } from "zod";
import type { ChromiumFontFileValidation } from "./chromium-font-trace-files";
import { identityKey, parseFontIdentity } from "./chromium-font-trace-identity";
import { parseDescriptor, parsePaintSerial, parseTransform } from "./chromium-font-trace-parse";
import type {
  EventArgs,
  FontIdentity,
  ScalerRejectionToken,
  traceEventSchema,
} from "./chromium-font-trace-types";

export type TraceState = {
  retained: Map<string, { begin: boolean; end: boolean }>;
  strikes: Map<string, Set<number>>;
  scalers: Map<string, { identity: FontIdentity }>;
  scalerEvents: Set<string>;
  scalerRejections: Map<string, Set<ScalerRejectionToken>>;
  conflictingDescriptors: Set<string>;
};

const descriptorKey = (args: EventArgs, descriptor: { sha: string; length: number }): string =>
  `${args.processId}:${args.processRole}:${descriptor.sha}:${descriptor.length}`;

function recordRetained(state: TraceState, args: EventArgs, serial: number): void {
  const key = `${args.processId}:${args.processRole}:${serial}`;
  const value = state.retained.get(key) ?? { begin: false, end: false };
  if (args.paintPhase === "begin" && parseTransform(args)) value.begin = true;
  if (args.paintPhase === "end") value.end = true;
  state.retained.set(key, value);
}

function recordStrike(state: TraceState, args: EventArgs, serial: number): void {
  const descriptor = parseDescriptor(args);
  if (descriptor === undefined) return;
  const key = descriptorKey(args, descriptor);
  const serials = state.strikes.get(key) ?? new Set<number>();
  serials.add(serial);
  state.strikes.set(key, serials);
}

function recordScaler(state: TraceState, args: EventArgs, files: ChromiumFontFileValidation): void {
  const descriptor = parseDescriptor(args);
  if (descriptor === undefined) return;
  const key = descriptorKey(args, descriptor);
  state.scalerEvents.add(key);
  const parsed = parseFontIdentity(args, files);
  if (parsed.identity === undefined) {
    const rejections = state.scalerRejections.get(key) ?? new Set<ScalerRejectionToken>();
    rejections.add(parsed.rejection);
    state.scalerRejections.set(key, rejections);
    return;
  }
  const identity = parsed.identity;
  if (state.conflictingDescriptors.has(key)) return;
  const previous = state.scalers.get(key);
  if (previous !== undefined && identityKey(previous.identity) !== identityKey(identity)) {
    state.conflictingDescriptors.add(key);
    state.scalers.delete(key);
  } else if (previous === undefined) state.scalers.set(key, { identity });
  else if (
    previous.identity.physicalFilePath !== identity.physicalFilePath ||
    previous.identity.postScriptName !== identity.postScriptName
  )
    delete previous.identity.physicalFilePath;
}

export function collectState(
  events: z.infer<typeof traceEventSchema>[],
  files: ChromiumFontFileValidation,
): TraceState {
  const state: TraceState = {
    retained: new Map(),
    strikes: new Map(),
    scalers: new Map(),
    scalerEvents: new Set(),
    scalerRejections: new Map(),
    conflictingDescriptors: new Set(),
  };
  for (const event of events) {
    const serial = parsePaintSerial(event.args);
    if (serial === undefined) continue;
    if (event.name === "retained-paint") recordRetained(state, event.args, serial);
    else if (event.name === "strike-cache") recordStrike(state, event.args, serial);
    else recordScaler(state, event.args, files);
  }
  return state;
}
