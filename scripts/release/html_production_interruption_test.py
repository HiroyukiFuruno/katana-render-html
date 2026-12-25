from __future__ import annotations

import unittest

from html_production_interruption import (
    BatchBudgetExhausted,
    InterruptionPolicy,
    WorkerHostLoadExhausted,
)


class InterruptionPolicyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = InterruptionPolicy(batch_mode=True, fixed_reference=True, fixed_epoch=False)
        self.busy = WorkerHostLoadExhausted("host load remained above limit")

    def test_first_saved_condition_remains_the_resume_target(self) -> None:
        for samples in (1, 2, 5):
            with self.subTest(samples=samples):
                checkpoint = None
                for condition in ("A", "B"):
                    if samples:
                        checkpoint = condition
                    if not self.policy.can_defer(
                        self.busy, resuming=False, checkpoint_saved=checkpoint is not None,
                        attempts_recorded=True,
                    ):
                        break
                self.assertEqual(checkpoint, "A")

    def test_only_empty_observed_attempts_can_be_deferred(self) -> None:
        self.assertTrue(self.policy.can_defer(
            self.busy, resuming=False, checkpoint_saved=False, attempts_recorded=True,
        ))
        for resuming, recorded in ((True, True), (True, False), (False, False)):
            with self.subTest(resuming=resuming, recorded=recorded):
                self.assertFalse(self.policy.can_defer(
                    self.busy, resuming=resuming, checkpoint_saved=False, attempts_recorded=recorded,
                ))

    def test_nonresumable_modes_and_other_exceptions_stop_the_batch(self) -> None:
        for policy in (
            InterruptionPolicy(False, True, False),
            InterruptionPolicy(True, False, False),
            InterruptionPolicy(True, True, True),
        ):
            with self.subTest(policy=policy):
                self.assertFalse(policy.saves_progress)
                self.assertFalse(policy.can_defer(
                    self.busy, resuming=False, checkpoint_saved=False, attempts_recorded=True,
                ))
        for error in (BatchBudgetExhausted("budget"), ValueError("worker failed")):
            with self.subTest(error=type(error)):
                self.assertFalse(self.policy.can_defer(
                    error, resuming=False, checkpoint_saved=False, attempts_recorded=True,
                ))


if __name__ == "__main__":
    unittest.main()
