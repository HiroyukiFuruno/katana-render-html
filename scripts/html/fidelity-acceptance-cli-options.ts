import type { z } from "zod";
import { parseSystemFontObserver } from "./catalog-chrome-system-font-diagnostic";
import {
  catalogAcceptancePlan,
  catalogDiagnosticCapturePlan,
} from "./fidelity-acceptance-cli-plan";
import {
  type CapturePlan,
  type FidelityAcceptancePlan,
  type LegacyCaptureMode,
  modeSchema,
  type ReportsPlan,
} from "./fidelity-acceptance-cli-types";

const capturePlans: Record<LegacyCaptureMode, CapturePlan> = {
  "input-state-final": {
    kind: "input-state",
    buildReport: "tmp/html-fidelity/input-state/test-build.jsonl",
    output: "tmp/html-fidelity/input-state",
    threshold: 99,
  },
  "input-state-interim": {
    kind: "input-state",
    buildReport: "tmp/html-fidelity/input-state-interim/test-build.jsonl",
    output: "tmp/html-fidelity/input-state-interim",
    threshold: 90,
    options: { phase: "interim" },
  },
  "input-state-release95": {
    kind: "input-state",
    buildReport: "tmp/html-fidelity/input-state-release95/test-build.jsonl",
    output: "tmp/html-fidelity/input-state-release95",
    threshold: 95,
    options: { phase: "release95" },
  },
  "dynamic-final": {
    kind: "dynamic",
    buildReport: "tmp/html-fidelity/dynamic/test-build.jsonl",
    output: "tmp/html-fidelity/dynamic",
    threshold: 99,
  },
  "dynamic-interim": {
    kind: "dynamic",
    buildReport: "tmp/html-fidelity/dynamic-interim/test-build.jsonl",
    output: "tmp/html-fidelity/dynamic-interim",
    threshold: 90,
    options: { phase: "interim" },
  },
  "dynamic-release95": {
    kind: "dynamic",
    buildReport: "tmp/html-fidelity/dynamic-release95/test-build.jsonl",
    output: "tmp/html-fidelity/dynamic-release95",
    threshold: 95,
    options: { phase: "release95" },
  },
};

export function fidelityAcceptancePlan(argv: readonly string[]): FidelityAcceptancePlan {
  const mode = modeSchema.parse(argv[0]);
  if (mode === "catalog-stage90-system-fonts")
    return { kind: mode, observer: parseSystemFontObserver(argv.slice(1)) };
  const catalogPlan = catalogModePlan(mode, argv);
  if (catalogPlan) return catalogPlan;
  const reportPlan = reportsModePlan(mode, argv);
  if (reportPlan) return reportPlan;
  const plan = capturePlans[mode as LegacyCaptureMode];
  if (!plan) throw new Error("capture acceptance mode is invalid");
  const root = acceptanceRunRoot(argv, 2);
  const output = root ? plan.output.replace("tmp/html-fidelity/", `${root}/`) : plan.output;
  const buildReport = `${output}/test-build.jsonl`;
  if (argv[1] !== buildReport)
    throw new Error("capture acceptance mode requires its fixed build report argument");
  return {
    ...plan,
    output,
    buildReport,
    ...(plan.options ? { options: { ...plan.options } } : {}),
  };
}

function acceptanceRunRoot(argv: readonly string[], offset: number): string | undefined {
  if (argv.length === offset) return undefined;
  const root = argv[offset + 1];
  if (
    argv.length !== offset + 2 ||
    argv[offset] !== "--run-root" ||
    !root ||
    !/^tmp\/html-fidelity-runs\/[A-Za-z0-9][A-Za-z0-9._-]*$/.test(root)
  )
    throw new Error("invalid fidelity run root");
  return root;
}

function catalogModePlan(
  mode: z.infer<typeof modeSchema>,
  argv: readonly string[],
): FidelityAcceptancePlan | undefined {
  if (mode === "catalog-stage90-validate-binary-closure") {
    if (argv.length !== 2 || !argv[1])
      throw new Error("catalog binary closure requires one request");
    return { kind: mode, request: argv[1] };
  }
  if (mode === "catalog-stage90-plan") {
    const output = argv[1];
    if (argv.length !== 2 || !output)
      throw new Error("catalog stage90 plan requires one output path");
    return { kind: mode, output, acceptance: false };
  }
  if (mode === "catalog-stage90-diagnostic-capture") return catalogDiagnosticCapturePlan(argv);
  if (mode === "catalog-stage90-capture" || mode === "catalog-stage90-validate")
    return catalogAcceptancePlan(mode, argv);
  if (mode === "catalog-stage90-validate-captures") {
    if (argv.length !== 3 || argv.slice(1).some((argument) => argument.length === 0))
      throw new Error("catalog capture validation requires a capture manifest and condition plan");
    return {
      kind: mode,
      captureManifest: argv[1] as string,
      conditionPlan: argv[2] as string,
    };
  }
  return undefined;
}

function reportsModePlan(
  mode: z.infer<typeof modeSchema>,
  argv: readonly string[],
): ReportsPlan | undefined {
  if (mode !== "reports-final" && mode !== "reports-interim" && mode !== "reports-release95")
    return undefined;
  const root = acceptanceRunRoot(argv, 1);
  const plan: ReportsPlan =
    mode === "reports-final"
      ? {
          kind: "reports",
          phase: "final",
          visualReport: "tmp/html-fidelity/visual-feature-results.json",
          scriptReport: "tmp/html-fidelity/dynamic/script-feature-results.json",
        }
      : mode === "reports-interim"
        ? {
            kind: "reports",
            phase: "interim",
            visualReport: "tmp/html-fidelity/interim/interim-visual-feature-results.json",
            scriptReport: "tmp/html-fidelity/dynamic-interim/interim-script-feature-results.json",
          }
        : {
            kind: "reports",
            phase: "release95",
            visualReport: "tmp/html-fidelity/release95/release95-visual-feature-results.json",
            scriptReport:
              "tmp/html-fidelity/dynamic-release95/release95-script-feature-results.json",
          };
  return root
    ? {
        ...plan,
        visualReport: plan.visualReport.replace("tmp/html-fidelity/", `${root}/`),
        scriptReport: plan.scriptReport.replace("tmp/html-fidelity/", `${root}/`),
      }
    : plan;
}
