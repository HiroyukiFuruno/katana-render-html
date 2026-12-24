import { parentPort, workerData } from "node:worker_threads";
import type { WidthJob } from "./fidelity-scheduling";
import { runWidth } from "./fidelity-suite";

if (!parentPort) throw new Error("A viewport worker requires a parent port");
const job: WidthJob = workerData;
try {
  parentPort.postMessage(await runWidth(job));
} finally {
  parentPort.close();
}
