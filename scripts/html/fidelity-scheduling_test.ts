import { describe, expect, test } from "bun:test";
import { runInOrder, viewportConcurrency } from "./fidelity-scheduling";

const GIB = 2 ** 30;

describe("fidelity scheduling", () => {
  test("limits concurrency by memory, CPU, and viewport count", () => {
    expect(viewportConcurrency(12, 12, 36 * GIB, 20 * GIB)).toBe(4);
    expect(viewportConcurrency(12, 6, 36 * GIB, 20 * GIB)).toBe(2);
    expect(viewportConcurrency(2, 12, 36 * GIB, 20 * GIB)).toBe(2);
  });

  test("keeps one slot when available memory is below the reserve", () => {
    expect(viewportConcurrency(0, 0, 0, 0)).toBe(1);
    expect(viewportConcurrency(8, 8, 2 * GIB, GIB)).toBe(1);
  });

  test("returns results in input order when jobs finish out of order", async () => {
    const resolvers: Array<(value: string) => void> = [];
    const started: number[] = [];
    const resultPromise = runInOrder([0, 1, 2], 2, (job) => {
      started.push(job);
      return new Promise<string>((resolve) => resolvers.push(resolve));
    });

    await Promise.resolve();
    expect(started).toEqual([0, 1]);
    resolvers[1]?.("one");
    await Promise.resolve();
    expect(started).toEqual([0, 1, 2]);
    resolvers[2]?.("two");
    resolvers[0]?.("zero");
    await expect(resultPromise).resolves.toEqual(["zero", "one", "two"]);
  });

  test("does not start new jobs after failure and waits for active jobs", async () => {
    const resolvers: Array<(value?: string) => void> = [];
    const rejecters: Array<(error: Error) => void> = [];
    const started: number[] = [];
    const resultPromise = runInOrder([0, 1, 2], 2, (job) => {
      started.push(job);
      return new Promise<string>((resolve, reject) => {
        resolvers.push(resolve);
        rejecters.push(reject);
      });
    });

    await Promise.resolve();
    expect(started).toEqual([0, 1]);
    rejecters[0]?.(new Error("job failed"));
    await Promise.resolve();
    expect(started).toEqual([0, 1]);

    let settled = false;
    void resultPromise.then(
      () => {
        settled = true;
      },
      () => {
        settled = true;
      },
    );
    await Promise.resolve();
    expect(settled).toBe(false);
    resolvers[1]?.("one");
    await expect(resultPromise).rejects.toThrow("job failed");
    expect(started).toEqual([0, 1]);
  });
});
