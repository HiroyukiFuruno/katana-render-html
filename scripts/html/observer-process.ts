import type { ChildProcess } from "node:child_process";
import type { Browser, BrowserServer } from "playwright";

export type ObserverBrowserObservation = {
  processId: number | null;
  actualExitCode: number | null;
  signalCode: NodeJS.Signals | null;
  stderr: string;
  stderrAvailable: boolean;
  argv: string[];
};

export class ObserverBrowserFailure extends Error {
  constructor(
    message: string,
    readonly originalFailure: unknown,
    readonly browser: ObserverBrowserObservation,
    readonly cleanupFailures: readonly string[],
  ) {
    super(message);
    this.name = "ObserverBrowserFailure";
    this.cause = originalFailure;
  }
}

export type CaptureAttempt<T> =
  | { browser: Browser | undefined; captured: true; value: T; failure?: undefined }
  | { browser: Browser | undefined; captured: false; value?: undefined; failure: unknown };

type ProcessExit = { code: number | null; signal: NodeJS.Signals | null };

export function monitorBrowserProcess(process: ChildProcess): {
  closed: Promise<ProcessExit>;
  stderr: () => string;
  stderrAvailable: boolean;
  failure: () => string | undefined;
} {
  const chunks: Buffer[] = [];
  let processFailure: string | undefined;
  let stderrFailure: string | undefined;
  const stderrAvailable = process.stderr !== null;
  process.stderr?.on("data", (chunk: Buffer | string) => chunks.push(Buffer.from(chunk)));
  process.stderr?.on("error", (error) => {
    stderrFailure = errorMessage(error);
  });
  process.on("error", (error) => {
    processFailure = errorMessage(error);
  });
  const closed = new Promise<ProcessExit>((resolve) => {
    process.once("close", (code, signal) => resolve({ code, signal }));
  });
  return {
    closed,
    stderr: () => Buffer.concat(chunks).toString("utf8"),
    stderrAvailable,
    failure: () => processFailure ?? stderrFailure,
  };
}

export async function closeBrowser(
  server: BrowserServer,
  browser: Browser | undefined,
): Promise<string[]> {
  const failures: string[] = [];
  if (browser) {
    try {
      await browser.close();
    } catch (error) {
      failures.push(errorMessage(error));
    }
  }
  let closed = false;
  try {
    await server.close();
    closed = true;
  } catch (error) {
    failures.push(errorMessage(error));
  }
  if (!closed) {
    try {
      await server.kill();
    } catch (error) {
      failures.push(errorMessage(error));
    }
  }
  return failures;
}

export function browserObservation(
  process: ChildProcess,
  exit: ProcessExit,
  stderr: string,
  stderrAvailable: boolean,
): ObserverBrowserObservation {
  return {
    processId: process.pid ?? null,
    actualExitCode: exit.code,
    signalCode: exit.signal,
    stderr,
    stderrAvailable,
    argv: process.spawnargs.slice(),
  };
}

export function browserFailure<T>(
  attempt: CaptureAttempt<T>,
  browser: ObserverBrowserObservation,
  cleanupFailures: string[],
): ObserverBrowserFailure | undefined {
  if (
    attempt.captured &&
    cleanupFailures.length === 0 &&
    browser.actualExitCode === 0 &&
    browser.signalCode === null &&
    browser.processId !== null &&
    browser.stderrAvailable
  )
    return undefined;
  const cause = attempt.captured
    ? (cleanupFailures[0] ??
      new Error(
        `observer Chrome exited with ${browser.actualExitCode ?? browser.signalCode ?? "unknown status"}`,
      ))
    : attempt.failure;
  return new ObserverBrowserFailure(
    `observer Chrome capture failed: ${errorMessage(cause)}`,
    cause,
    browser,
    cleanupFailures,
  );
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? `${error.name}: ${error.message}` : String(error);
}
