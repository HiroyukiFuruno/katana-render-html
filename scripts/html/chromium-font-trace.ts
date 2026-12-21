import { createHash } from "node:crypto";
import fs from "node:fs";
import { ChromiumFontFileValidation } from "./chromium-font-trace-files";
import { identityKey } from "./chromium-font-trace-identity";
import { readEvents } from "./chromium-font-trace-parse";
import { collectState, type TraceState } from "./chromium-font-trace-state";
import {
  type ChromiumFontInstance,
  type ChromiumFontTrace,
  type ChromiumFontTraceOptions,
  type FontIdentity,
  OBSERVER_SCALER_REJECTION_CODES,
  type ScalerRejectionToken,
  SHA256,
} from "./chromium-font-trace-types";

export { ChromiumFontFileValidation } from "./chromium-font-trace-files";
export {
  type ChromiumFontInstance,
  type ChromiumFontTrace,
  type ChromiumFontTraceOptions,
  OBSERVER_SCALER_REJECTION_CODES,
} from "./chromium-font-trace-types";

function missingScalerError(state: TraceState, key: string): Error {
  const tokens = new Set<ScalerRejectionToken>();
  if (!state.scalerEvents.has(key)) tokens.add("observer-scaler-no-event");
  if (state.conflictingDescriptors.has(key)) tokens.add("observer-scaler-conflicting-descriptor");
  for (const token of state.scalerRejections.get(key) ?? []) tokens.add(token);
  if (tokens.size === 0) tokens.add("observer-scaler-no-event");
  const ordered = OBSERVER_SCALER_REJECTION_CODES.filter((token) => tokens.has(token));
  return new Error(`used strike has no joined scaler: ${ordered.join(" ")}`);
}

function usedStrikeSerials(state: TraceState, key: string, serials: ReadonlySet<number>): number[] {
  const [processId, processRole] = key.split(":");
  return [...serials].filter((serial) =>
    state.retained.has(`${processId}:${processRole}:${serial}`),
  );
}

function mergeJoinedInstance(
  instances: Map<string, ChromiumFontInstance>,
  identity: FontIdentity,
  serial: number,
): void {
  const key = identityKey(identity);
  const prior = instances.get(key);
  const physicalFilePath =
    prior === undefined ||
    (prior.physicalFilePath === identity.physicalFilePath &&
      prior.postScriptName === identity.postScriptName)
      ? identity.physicalFilePath
      : undefined;
  const { physicalFilePath: _discardedPhysicalFilePath, ...identityWithoutPhysicalPath } = identity;
  instances.set(key, {
    ...identityWithoutPhysicalPath,
    ...(physicalFilePath === undefined ? {} : { physicalFilePath }),
    paintSerials: [...(prior?.paintSerials ?? []), serial].sort((a, b) => a - b),
    join: {
      retainedPaintCount: (prior?.join.retainedPaintCount ?? 0) + 1,
      strikeCacheCount: (prior?.join.strikeCacheCount ?? 0) + 1,
      scalerFontCount: 1,
    },
  });
}

function joinUsedStrikes(
  instances: Map<string, ChromiumFontInstance>,
  retained: TraceState["retained"],
  identity: FontIdentity,
  serials: readonly number[],
): void {
  for (const serial of serials) {
    const paint = retained.get(`${identity.processId}:${identity.processRole}:${serial}`);
    if (paint?.begin !== true || paint.end !== true)
      throw new Error("used strike has incomplete retained paint");
    mergeJoinedInstance(instances, identity, serial);
  }
}

function joinInstances(state: TraceState): ChromiumFontInstance[] {
  const instances = new Map<string, ChromiumFontInstance>();
  for (const [key, serials] of state.strikes) {
    const scaler = state.scalers.get(key);
    const usedSerials = usedStrikeSerials(state, key, serials);
    if (usedSerials.length === 0) continue;
    if (scaler === undefined) throw missingScalerError(state, key);
    joinUsedStrikes(instances, state.retained, scaler.identity, usedSerials);
  }
  return [...instances.values()];
}

export function readChromiumFontTrace(
  options: ChromiumFontTraceOptions,
  files = new ChromiumFontFileValidation(),
): ChromiumFontTrace {
  if (!SHA256.test(options.traceSha256) || options.sessionId.length === 0)
    throw new Error("invalid trace contract");
  const bytes = fs.readFileSync(options.tracePath);
  const digest = createHash("sha256").update(bytes).digest("hex");
  if (digest !== options.traceSha256) throw new Error("trace SHA256 mismatch");
  const instances = joinInstances(
    collectState(readEvents(options.tracePath, options.sessionId), files),
  );
  files.verifyUnchanged();
  if (instances.length === 0) throw new Error("no joined retained-paint font instance");
  return {
    traceSha256: options.traceSha256,
    sessionId: options.sessionId,
    instances,
  };
}
