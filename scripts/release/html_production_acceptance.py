from __future__ import annotations

from collections.abc import Sequence

import html_performance_memory_policy as memory_policy
import verify_html_performance_evidence as gate
from html_production_interruption import BatchBudgetExhausted


def _batch_policy_accepted(
    batch_failure: BaseException | None,
    results: Sequence[gate.JsonObject],
    resumed_policy_accepted: bool,
) -> bool:
    if batch_failure is not None and not isinstance(batch_failure, BatchBudgetExhausted):
        return False
    if not resumed_policy_accepted:
        return False
    non_comparable_ids: set[str] = set()
    for result in results:
        policy = gate._object(result.get("policy"), "condition policy")
        saved_memory = result.get("memoryPolicy")
        if result.get("comparisonStatus") == "fixedReference":
            from html_performance_fixed_memory import POLICY_VERSION

            fixed_memory = gate._object(saved_memory, "fixed reference memory policy")
            if (fixed_memory.get("version") != POLICY_VERSION or fixed_memory.get("policyPass") is not True
                    or policy != {"version": POLICY_VERSION, "policyPass": True, "phaseRecords": len(gate.PHASES) * 25}):
                return False
            continue
        if saved_memory is not None:
            memory = gate._object(saved_memory, "memory policy")
            retention = gate._object(memory.get("retention"), "retention policy")
            if (memory.get("version") not in memory_policy.SUPPORTED_POLICY_VERSIONS
                    or retention.get("retention_allowed") is not True
                    or (result.get("comparisonStatus") == "paired"
                        and memory.get("policyPass") is not True)):
                return False
        if result.get("comparisonStatus") == "nonComparable":
            condition_id = gate._text(policy.get("conditionId"),
                                      "non-comparable condition id")
            fragment = gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES.get(condition_id)
            if (fragment is None or policy.get("fragment") != fragment
                    or policy.get("status") != "nonComparable"
                    or policy.get("policyPass") is not False
                    or policy.get("reason") != "known baseline fragment navigation refusal"
                    or policy.get("candidateOperationalPass") is not True
                    or type(policy.get("candidateSamples")) is not int
                    or policy.get("candidateSamples") != 25
                    or type(policy.get("phaseRecords")) is not int
                    or policy.get("phaseRecords") != len(gate.PHASES) * 25
                    or condition_id in non_comparable_ids):
                return False
            non_comparable_ids.add(condition_id)
            continue
        if (result.get("comparisonStatus") != "paired" or policy.get("status") is not None
                or (saved_memory is None and policy.get("policyPass") is not True)):
            return False
    if len(results) == 84:
        return (not non_comparable_ids
                or non_comparable_ids == set(gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES))
    return len(non_comparable_ids) <= len(gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES)


def _batch_formal_acceptance(
    condition_ids: Sequence[str], complete_ids: Sequence[str], policy_accepted: bool,
) -> bool:
    return policy_accepted and len(condition_ids) == 84 and len(complete_ids) == 84
