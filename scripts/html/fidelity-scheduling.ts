import os from "node:os";
import { Worker } from "node:worker_threads";
import { readSystemFreeMemoryBytes } from "katana-render-validation/reference-score/parallel-budget";
import type { CaseResult, SuiteOptions, SuiteViewport } from "./fidelity-model";

interface CaptureInputs {
  options: SuiteOptions;
  inputs: string[];
  binarySha256: string;
  tocBinarySha256: string | null;
}

export interface WidthJob extends CaptureInputs {
  viewport: SuiteViewport;
}

type CaptureRows = CaseResult[][];

export function viewportConcurrency(
  viewportCount: number,
  cpuCount: number,
  memoryBytes: number,
  availableBytes: number,
): number {
  const slotBytes = 2 * 1024 ** 3;
  const available = Math.min(memoryBytes / 3, availableBytes - slotBytes);
  return Math.max(1, Math.min(viewportCount, Math.floor(cpuCount / 3), Math.floor(available / slotBytes)));
}

export async function runInOrder<T, R>(
  jobs: readonly T[],
  limit: number,
  task: (job: T) => Promise<R>,
): Promise<R[]> {
  if (!Number.isSafeInteger(limit) || limit < 1) throw new Error("Invalid viewport concurrency");
  const queue = jobs.entries();
  const results: R[] = [];
  const failures: unknown[] = [];
  async function consume() {
    while (failures.length === 0) {
      const item = queue.next();
      if (item.done) return;
      const [index, job] = item.value;
      try {
        results[index] = await task(job);
      } catch (error) {
        failures.push(error);
      }
    }
  }
  // 失敗時も稼働中のChromeとprobeが終了するまで管理対象を解放しない。
  await Promise.all(Array.from({ length: Math.min(limit, jobs.length) }, consume));
  if (failures.length) throw failures[0];
  return results;
}

function captureInWorker(job: WidthJob): Promise<CaptureRows> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL("./fidelity-worker.ts", import.meta.url), { workerData: job });
    let output: CaptureRows | undefined;
    let failure: Error | undefined;
    worker.on("message", (message: CaptureRows) => {
      if (output !== undefined) failure = new Error("Duplicate viewport result");
      output = message;
    });
    worker.on("error", (error: Error) => {
      failure = error;
    });
    worker.once("exit", (code) => {
      if (failure) reject(failure);
      else if (code !== 0 || !Array.isArray(output) || output.length !== job.inputs.length) {
        reject(new Error(`Incomplete viewport ${job.viewport.width}, exit ${code}`));
      } else resolve(output);
    });
  });
}

export async function runCaptures(
  inputs: CaptureInputs,
  viewports: readonly SuiteViewport[],
  capture: (job: WidthJob) => Promise<CaptureRows>,
): Promise<CaseResult[]> {
  const limit = viewportConcurrency(
    viewports.length, os.availableParallelism(), os.totalmem(), readSystemFreeMemoryBytes(),
  );
  console.log(`HTML viewport workers: ${limit}`);
  const jobs = viewports.map((viewport) => ({ ...inputs, viewport }));
  const widths = await runInOrder(jobs, limit, limit === 1 ? capture : captureInWorker);
  // レポートは従来の入力順、画面幅順、スクロール・目次順を維持する。
  return inputs.inputs.flatMap((_, index) =>
    widths.flatMap((groups) => {
      const rows = groups[index];
      if (!Array.isArray(rows) || !rows.length) throw new Error("Missing viewport observations");
      return rows;
    }),
  );
}
