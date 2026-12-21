import path from "node:path";
import { collectRuntimeBundleToolFingerprint } from "katana-render-validation/native-build/runtime-bundle-tool-fingerprint";
import type { JsonValue } from "./dynamic-state";

export const CORETEXT_FIXTURE_AXIS_ID = 2_003_265_652;
export const CORETEXT_FIXTURE_AXIS_MINIMUM = 100;
export const CORETEXT_FIXTURE_AXIS_MAXIMUM = 900;
export const CORETEXT_FIXTURE_AXIS_DEFAULT = 400;

export type JsonObject = { [key: string]: JsonValue };
export const producerTools = collectRuntimeBundleToolFingerprint(path.resolve("."));

type NavigationLinkFixture = JsonObject & {
  pointerTrace: JsonValue[];
  frame: { generation: number; contentHeight: number; scrollY: number };
  scrollY: number;
};
export type NavigationFixture = { links: NavigationLinkFixture[]; targetNodeId: number };
export type PointerTraceOptions = {
  startGeneration: number;
  startScrollY: number;
  finalScrollY: number;
};
export type Viewport = { width: number; height: number; scale: number };

export const viewports: Viewport[] = [
  { width: 1280, height: 900, scale: 1 },
  { width: 960, height: 720, scale: 1 },
  { width: 620, height: 900, scale: 1 },
];
