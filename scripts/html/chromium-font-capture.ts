import type { ChildProcess } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import { type Browser, type BrowserServer, chromium } from "playwright";
import { type ChromiumFontTrace, readChromiumFontTrace } from "./chromium-font-trace";
import {
  browserFailure, browserObservation, type CaptureAttempt, closeBrowser,
  errorMessage, monitorBrowserProcess, ObserverBrowserFailure,
} from "./observer-process";
import { assertObserverLanguage, chromeReferenceLanguage, observerLanguageArgument } from "./observer-locale";

export {
  browserFailure, type CaptureAttempt, ObserverBrowserFailure, type ObserverBrowserObservation,
} from "./observer-process";

export function observerLaunchArguments(sessionId: string, tracePath: string): string[] {
  if (sessionId.length === 0 || tracePath.length === 0)
    throw new Error("observer trace binding is incomplete");
  return [
    "--trace-startup=katana.font-observer",
    "--trace-startup-format=json",
    `--trace-startup-file=${tracePath}`,
    `--katana-actual-font-observer-session=${sessionId}`,
  ];
}

function assertExecutable(executablePath: string, executableSha256: string): void {
  if (
    fs.realpathSync(executablePath) !== executablePath ||
    createHash("sha256").update(fs.readFileSync(executablePath)).digest("hex") !== executableSha256
  )
    throw new Error("observer Chrome executable physical pin differs");
}

export async function withObserverBrowser<T>(options: {
  executablePath: string;
  executableSha256: string;
  tracePath: string;
  sessionId: string;
  capture: (browser: Awaited<ReturnType<typeof chromium.connect>>) => Promise<T>;
}): Promise<{
  value: T;
  trace: ChromiumFontTrace;
  processId: number;
  actualExitCode: number;
  stderr: string;
  argv: string[];
}> {
  const language = await chromeReferenceLanguage();
  const argv = [
    ...observerLaunchArguments(options.sessionId, options.tracePath),
    observerLanguageArgument(language),
  ];
  assertExecutable(options.executablePath, options.executableSha256);
  if (fs.existsSync(options.tracePath)) throw new Error("observer trace already exists");
  const server = await chromium.launchServer({
    executablePath: options.executablePath,
    headless: true,
    args: argv,
  });
  const process = server.process();
  const monitor = monitorBrowserProcess(process);
  const attempt = await captureBrowser(server, process, options);
  const cleanupFailures = await closeBrowser(server, attempt.browser);
  const exit = await monitor.closed;
  if (monitor.failure() !== undefined) cleanupFailures.push(monitor.failure() ?? "");
  const observation = browserObservation(process, exit, monitor.stderr(), monitor.stderrAvailable);
  const failure = browserFailure(attempt, observation, cleanupFailures);
  if (failure) throw failure;
  if (!attempt.captured || observation.processId === null || observation.actualExitCode !== 0)
    throw new Error("observer browser success state is incomplete");
  try {
    assertExecutable(options.executablePath, options.executableSha256);
    assertObserverLanguage(observation.argv, language);
    const trace = readObserverTrace(options.tracePath, options.sessionId);
    return {
      value: attempt.value,
      trace,
      processId: observation.processId,
      actualExitCode: observation.actualExitCode,
      stderr: observation.stderr,
      argv: observation.argv,
    };
  } catch (error) {
    throw new ObserverBrowserFailure(
      `observer Chrome evidence validation failed: ${errorMessage(error)}`,
      error,
      observation,
      cleanupFailures,
    );
  }
}

async function captureBrowser<T>(
  server: BrowserServer,
  process: ChildProcess,
  options: {
    executablePath: string;
    executableSha256: string;
    capture: (browser: Browser) => Promise<T>;
  },
): Promise<CaptureAttempt<T>> {
  let browser: Browser | undefined;
  try {
    if (!process.pid) throw new Error("observer Chrome process id is unavailable");
    if (!process.stderr) throw new Error("observer Chrome stderr stream is unavailable");
    if (!process.spawnfile || fs.realpathSync(process.spawnfile) !== options.executablePath)
      throw new Error("observer Chrome executable path mismatch");
    assertExecutable(process.spawnfile, options.executableSha256);
    browser = await chromium.connect(server.wsEndpoint());
    return { browser, captured: true, value: await options.capture(browser) };
  } catch (failure) {
    return { browser, captured: false, value: undefined, failure };
  }
}

function readObserverTrace(tracePath: string, sessionId: string): ChromiumFontTrace {
  const bytes = fs.readFileSync(tracePath);
  const traceSha256 = createHash("sha256").update(bytes).digest("hex");
  return readChromiumFontTrace({ tracePath, traceSha256, sessionId });
}
