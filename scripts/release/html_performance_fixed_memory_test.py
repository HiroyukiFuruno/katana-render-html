import unittest

import html_performance_fixed_memory as fixed
import html_performance_memory_policy as memory
import verify_html_performance_evidence as gate


def samples(elapsed: float, peak_bytes: int) -> list[gate.JsonObject]:
    values: list[gate.JsonObject] = []
    for _ in range(25):
        phases: gate.JsonObject = {}
        for name in gate.PHASES:
            data: gate.JsonObject = {"elapsed_ms": elapsed, "peak_rss_bytes": peak_bytes}
            phases[name] = {"measurement": data} if name in ("post_operation", "same_session_resize") else data
        values.append({"phases": phases})
    return values


def reference(elapsed: float, peak_bytes: int) -> fixed.FrozenMeasurements:
    return fixed.FrozenMeasurements({name: ((elapsed, float(peak_bytes)),) * 25 for name in gate.PHASES},
                                    no_scroll=False, full_y_matches_redisplay_rss=True)


class FixedMemoryTest(unittest.TestCase):
    def test_equal_samples_pass_the_fixed_reference_policy(self) -> None:
        baseline = reference(10.0, 100 * memory.MIB)
        verdict = fixed.evaluate_fixed_memory(baseline, samples(10.0, 100 * memory.MIB), [100 * memory.MIB] * 25)
        self.assertEqual(verdict["comparisonStatus"], "fixedReference")
        self.assertTrue(verdict["policyPass"])

    def test_rejects_slower_candidate_and_large_rss_even_with_a_speedup(self) -> None:
        baseline = reference(10.0, 100 * memory.MIB)
        for candidate in (samples(20.0, 100 * memory.MIB), samples(5.0, 110 * memory.MIB)):
            self.assertFalse(fixed.evaluate_fixed_memory(baseline, candidate, [100 * memory.MIB] * 25)["policyPass"])

    def test_rejects_retained_memory_growth(self) -> None:
        baseline = reference(10.0, 100 * memory.MIB)
        retained = [100 * memory.MIB] * 20 + [110 * memory.MIB] * 5
        self.assertFalse(fixed.evaluate_fixed_memory(baseline, samples(10.0, 100 * memory.MIB), retained)["policyPass"])
