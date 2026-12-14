import random
import unittest
from unittest.mock import patch

from mutado.engine import Request
from mutado.experiment import Job, POLICIES, order, trial


def task(due=2, priority=1):
    return Job(Request(1, 10, 20, priority, due, 0), 1, due, 10, 20)


class Experiments(unittest.TestCase):
    def test_staged_service(self):
        job = task()
        self.assertFalse(job.serve(5))
        self.assertFalse(job.serve(5))
        self.assertEqual(job.compute, 20)
        self.assertTrue(job.serve(5))

    def test_order(self):
        urgent, important, ordinary = task(1), task(2, 3), task()
        self.assertEqual(
            sorted([ordinary, important, urgent], key=order),
            [urgent, important, ordinary],
        )

    def test_deadline_is_inclusive(self):
        for due, expected in [(1, (0, 1, 0)), (2, (1, 0, 0))]:
            with patch("mutado.experiment.workload", return_value=[task(due)]):
                result = trial(42, "nearest", nodes=1, drones=20, tasks=1, ticks=2)
            self.assertEqual(
                tuple(result[k] for k in ("completed", "expired", "unfinished")),
                expected,
            )

    def test_repeatability_and_accounting(self):
        state = random.getstate()
        for policy in POLICIES:
            row = trial(12, policy, tasks=100, ticks=30)
            self.assertEqual(row, trial(12, policy, tasks=100, ticks=30))
            self.assertEqual(row["completed"] + row["expired"] + row["unfinished"], 100)
        self.assertEqual(random.getstate(), state)

    def test_end_of_run_is_not_a_deadline(self):
        result = trial(42, "weighted", ticks=1, tasks=5)
        self.assertEqual(result["unfinished"], 5)
        self.assertEqual(result["expired"], 0)

    def test_power_transfer_changes_survival(self):
        self.assertGreater(
            trial(42, "nearest")["online"], trial(42, "nearest", wpt=False)["online"]
        )
