import type { JsonValue } from "./dynamic-state";

export const STAGE90_THRESHOLD = 90;
export const REQUIRED_PHASES = ["cold", "warm", "re-display", "full-Y", "post-operation"] as const;
export type StageImageKind = "viewport" | "scroll" | "toc" | "state";
export interface StageViewport {
  width: number;
  height: number;
  scale: number;
}

export interface Html84ConditionIdentity {
  conditionId: string;
  caseId: string;
  state: string;
  operationKind: string;
  targetSelector?: string;
  viewport: StageViewport;
  sourceSha256: string;
  binarySha256: string;
}

export interface TrustedImageExpectation {
  key: string;
  caseId: string;
  viewport: StageViewport;
  state: string;
  kind: StageImageKind;
  actualScrollY: number;
  maxScrollY: number;
  viewportHeight: number;
  sourceSha256: string;
  referenceSha256: string;
  expectedState?: JsonValue;
}
export interface PerformancePhase {
  name: string;
  observedMs: number;
  baselineMs: number;
  observedMemoryBytes: number;
  baselineMemoryBytes: number;
  measurementPairs: number;
}
export interface TrustedPerformance {
  environment: string;
  conditionId: string;
  phases: PerformancePhase[];
}
export interface TrustedStage90Expectations {
  profile: "stage90";
  threshold: 90;
  sourceSha256: string;
  binarySha256: string;
  images: TrustedImageExpectation[];
  tocKeys: string[];
  performance: TrustedPerformance;
}
export interface StageImageResult extends TrustedImageExpectation {
  rmseScore: number;
  maeScore: number;
  binarySha256: string;
  targetVisible: boolean;
  operationState: "matched";
  evidenceId: string;
  observedState?: JsonValue;
}
export interface Stage90Manifest {
  profile: "stage90";
  threshold: 90;
  sourceSha256: string;
  binarySha256: string;
  images: StageImageResult[];
  performance: { environment: string; conditionId: string; phases: PerformancePhase[] };
}

export interface AnonymousFidelityFailure {
  kind: "inventory" | "provenance" | "reference" | "score" | "scroll";
  key: string;
  message: string;
}

export interface CanonicalReport {
  htmlPath: string;
  htmlSha256: string;
  viewport: { width: number; height: number; scale: number };
  maxScrollY: number;
  scrollHeight?: number;
  scrolls?: Array<{ name: string; actual: number; capturePath: string }>;
  entries?: Array<{
    destination: string;
    hash: string;
    capturePath: string;
    targetVisible: boolean;
    scrollY: number;
  }>;
}
