from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

import html_performance_host_load as host_load
import verify_html_performance_evidence as gate
from html_production_pins import FilePin


def _require_cpu_busy_resume(bundle: gate.Bundle, attempts: Sequence[Mapping[str, FilePin]]) -> None:
    for attempt in attempts:
        manifest = bundle.json(attempt["pairManifest"])
        seen = 0
        for row in gate._objects(manifest.get("order"), "resume pair order"):
            for worker in gate._objects(row.get("workerAttempts"), "resume worker attempts"):
                record = bundle.json(worker["attemptRecord"])
                gate.require(record == {key: value for key, value in worker.items() if key != "attemptRecord"},
                             "resume worker attempt differs")
                tag = gate._object(record.get("hostLoad"), "resume host CPU load")
                gate.require(set(tag) == {"schema", "method", "version", "sampleIntervalSeconds",
                                          "intervalBeforeSeconds", "intervalDuringSeconds",
                                          "cpuTimesBefore", "cpuTimesDuring"}
                             and tag.get("schema") == "krr-host-cpu-busy-v1"
                             and tag.get("method") == "psutil.cpu_times_percent"
                             and tag.get("version") == host_load.VERSION
                             and tag.get("sampleIntervalSeconds") == host_load.INTERVAL_SECONDS,
                             "resume host CPU observation differs")
                before = tag.get("intervalBeforeSeconds")
                gate.require(not isinstance(before, bool) and isinstance(before, (int, float))
                             and math.isfinite(before) and before > 0,
                             "resume host CPU interval is invalid")
                gate.require(host_load.ratio_from_times(tag.get("cpuTimesBefore")) == record.get("loadRatioBefore"),
                             "resume host CPU ratio differs")
                during = tag.get("intervalDuringSeconds")
                if record.get("reason") == "host load observation unavailable":
                    gate.require(record.get("accepted") is False
                                 and record.get("loadRatioAfter") is None
                                 and not isinstance(during, bool) and isinstance(during, (int, float))
                                 and math.isfinite(during) and during >= host_load.INTERVAL_SECONDS,
                                 "resume unavailable host CPU observation differs")
                    try:
                        host_load.ratio_from_times(tag.get("cpuTimesDuring"))
                    except host_load.NoObservation:
                        pass
                    else:
                        raise ValueError("resume host CPU observation was available")
                else:
                    gate.require(not isinstance(during, bool) and isinstance(during, (int, float))
                                 and math.isfinite(during) and during >= host_load.INTERVAL_SECONDS,
                                 "resume host CPU interval is invalid")
                    gate.require(host_load.ratio_from_times(tag.get("cpuTimesDuring")) == record.get("loadRatioAfter"),
                                 "resume host CPU ratio differs")
                seen += 1
        gate.require(seen > 0, "resume worker CPU observations are absent")
