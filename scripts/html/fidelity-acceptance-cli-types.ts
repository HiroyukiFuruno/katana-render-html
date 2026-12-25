import { z } from "zod";
import type { parseSystemFontObserver } from "./catalog-chrome-system-font-diagnostic";
import type { JsonValue } from "./dynamic-state";
import type {
  CatalogStage90ChromeExecutablePin,
  CatalogStage90ResumeOptions,
} from "./visual-state-fidelity";

export const modeSchema = z.enum([
  "input-state-final",
  "input-state-interim",
  "input-state-release95",
  "dynamic-final",
  "dynamic-interim",
  "dynamic-release95",
  "reports-final",
  "reports-interim",
  "reports-release95",
  "catalog-stage90-plan",
  "catalog-stage90-capture",
  "catalog-stage90-diagnostic-capture",
  "catalog-stage90-system-fonts",
  "catalog-stage90-validate",
  "catalog-stage90-validate-captures",
  "catalog-stage90-validate-binary-closure",
]);

export type LegacyCaptureMode = Exclude<
  z.infer<typeof modeSchema>,
  | "reports-final"
  | "reports-interim"
  | "reports-release95"
  | "catalog-stage90-plan"
  | "catalog-stage90-capture"
  | "catalog-stage90-diagnostic-capture"
  | "catalog-stage90-system-fonts"
  | "catalog-stage90-validate"
  | "catalog-stage90-validate-captures"
  | "catalog-stage90-validate-binary-closure"
>;

export interface CapturePlan {
  kind: "input-state" | "dynamic";
  buildReport: string;
  output: string;
  threshold: 99 | 95 | 90;
  options?: { phase: "interim" | "release95" };
}

export interface ReportsPlan {
  kind: "reports";
  phase: "final" | "interim" | "release95";
  visualReport: string;
  scriptReport: string;
}

export interface CatalogCapturePlan {
  kind: "catalog-stage90-capture";
  buildReport: string;
  conditionPlan: string;
  output: string;
  threshold: 90;
  acceptance: false;
  resume?: CatalogStage90ResumeOptions;
  chromeExecutable?: CatalogStage90ChromeExecutablePin;
}

export interface CatalogDiagnosticCapturePlan
  extends Omit<CatalogCapturePlan, "kind" | "resume" | "chromeExecutable"> {
  kind: "catalog-stage90-diagnostic-capture";
  diagnosticConditions: string[];
  chromeExecutable: CatalogStage90ChromeExecutablePin & { fontObserver: true };
}

interface CatalogPlanWrite {
  kind: "catalog-stage90-plan";
  output: string;
  acceptance: false;
}

interface CatalogSystemFontsPlan {
  kind: "catalog-stage90-system-fonts";
  observer: ReturnType<typeof parseSystemFontObserver>;
}

interface CatalogValidatePlan {
  kind: "catalog-stage90-validate";
  candidateSuite: string;
  trustedPlan: string;
}

interface CatalogValidateCapturesPlan {
  kind: "catalog-stage90-validate-captures";
  captureManifest: string;
  conditionPlan: string;
}

interface CatalogValidateBinaryClosurePlan {
  kind: "catalog-stage90-validate-binary-closure";
  request: string;
}

export interface CatalogFontProbeValidation {
  report: JsonValue;
  request: PinnedProbeFile;
  response: PinnedProbeFile;
  requestCaptures: Array<{ [key: string]: JsonValue }>;
  responseCaptures: Array<{ [key: string]: JsonValue }>;
}

export interface PinnedProbeFile {
  path: string;
  sha256: string;
  size?: number;
}

export type FidelityAcceptancePlan =
  | CapturePlan
  | ReportsPlan
  | CatalogPlanWrite
  | CatalogDiagnosticCapturePlan
  | CatalogSystemFontsPlan
  | CatalogCapturePlan
  | CatalogValidatePlan
  | CatalogValidateCapturesPlan
  | CatalogValidateBinaryClosurePlan;
