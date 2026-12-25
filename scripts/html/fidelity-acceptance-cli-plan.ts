import path from "node:path";
import type {
  CatalogCapturePlan,
  CatalogDiagnosticCapturePlan,
  FidelityAcceptancePlan,
} from "./fidelity-acceptance-cli-types";
import type { CatalogStage90ChromeExecutablePin } from "./visual-state-fidelity";

export function catalogAcceptancePlan(
  mode: "catalog-stage90-capture" | "catalog-stage90-validate",
  argv: readonly string[],
): FidelityAcceptancePlan {
  if (mode === "catalog-stage90-capture") {
    return catalogCapturePlan(argv);
  }
  if (argv.length !== 3 || argv.slice(1).some((argument) => argument.length === 0))
    throw new Error(
      "catalog stage90 validation requires candidate suite and independent trusted plan",
    );
  return {
    kind: "catalog-stage90-validate",
    candidateSuite: argv[1] as string,
    trustedPlan: argv[2] as string,
  };
}

function catalogCapturePlan(argv: readonly string[]): CatalogCapturePlan {
  if (argv.includes("--font-observer")) return catalogObserverCapturePlan(argv);
  if (
    ![4, 6, 8, 10].includes(argv.length) ||
    argv.slice(1).some((argument) => argument.length === 0)
  )
    throw new Error(
      "catalog capture requires build report, exact plan, output, optional resume manifests, and optional Chrome executable path/SHA",
    );
  const chromeOptions = argv.length >= 8;
  if (
    argv.length === 6 &&
    (argv[4] === "--chrome-executable" ||
      argv[5] === "--chrome-executable-sha256" ||
      (path.isAbsolute(argv[4] as string) && /^[a-f0-9]{64}$/.test(argv[5] as string)))
  )
    throw new Error("catalog Chrome executable options require both explicit path/SHA flags");
  if (
    chromeOptions &&
    (argv[argv.length - 4] !== "--chrome-executable" ||
      argv[argv.length - 2] !== "--chrome-executable-sha256")
  )
    throw new Error("catalog Chrome executable options must use the explicit path/SHA flags");
  return {
    kind: "catalog-stage90-capture",
    buildReport: argv[1] as string,
    conditionPlan: argv[2] as string,
    output: argv[3] as string,
    threshold: 90,
    acceptance: false,
    ...(argv.length === 6 || argv.length === 10
      ? {
          resume: {
            observationManifestPath: argv[4] as string,
            finalizedManifestPath: argv[5] as string,
          },
        }
      : {}),
    ...(chromeOptions
      ? {
          chromeExecutable: parseCatalogChromeExecutable(
            argv[argv.length - 3] as string,
            argv[argv.length - 1] as string,
          ),
        }
      : {}),
  };
}

export function catalogDiagnosticCapturePlan(
  argv: readonly string[],
): CatalogDiagnosticCapturePlan {
  const marker = argv.indexOf("--diagnostic-conditions");
  if (marker < 4) throw new Error("catalog diagnostic capture requires condition selections");
  const optionIndex = argv.findIndex((value, index) => index > marker && value.startsWith("--"));
  const end = optionIndex < 0 ? argv.length : optionIndex;
  const diagnosticConditions = argv.slice(marker + 1, end);
  if (
    diagnosticConditions.length === 0 ||
    new Set(diagnosticConditions).size !== diagnosticConditions.length
  )
    throw new Error("catalog diagnostic capture requires unique condition selections");
  const plan = catalogObserverCapturePlan([...argv.slice(0, marker), ...argv.slice(end)]);
  if (plan.resume || !plan.chromeExecutable?.fontObserver)
    throw new Error("catalog diagnostic capture requires a pinned font observer without resume");
  return {
    ...plan,
    kind: "catalog-stage90-diagnostic-capture",
    diagnosticConditions,
    chromeExecutable: { ...plan.chromeExecutable, fontObserver: true },
  };
}

function catalogObserverCapturePlan(argv: readonly string[]): CatalogCapturePlan {
  if (
    argv.at(-1) !== "--font-observer" ||
    argv.filter((value) => value === "--font-observer").length !== 1
  )
    throw new Error("font observer requires one final explicit flag");
  const plan = catalogCapturePlan(argv.slice(0, -1));
  if (!plan.chromeExecutable) throw new Error("font observer requires a pinned executable");
  return { ...plan, chromeExecutable: { ...plan.chromeExecutable, fontObserver: true } };
}

function parseCatalogChromeExecutable(
  executablePath: string,
  executableSha256: string,
): CatalogStage90ChromeExecutablePin {
  if (!path.isAbsolute(executablePath) || !/^[a-f0-9]{64}$/.test(executableSha256))
    throw new Error("catalog Chrome executable option requires an absolute path and SHA-256 pin");
  return { executablePath, executableSha256 };
}
