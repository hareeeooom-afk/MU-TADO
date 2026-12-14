import random
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch
from archive import TESTVISUAL2 as reference
from mutado.scenario import build


class SimulationTests(unittest.TestCase):
    def test_reference(self):
        for seed in (7, 42):
            random.seed(seed)
            with redirect_stdout(StringIO()), patch("time.sleep"):
                expected = reference.execute_benchmark_profile(3, 30, 120, 20)
            random.seed(seed)
            fleet = build(3, 30, 120)
            for _ in range(20):
                fleet.step_simulation_frame()
            self.assertEqual(
                expected[:2],
                (sum(not n.is_dead for n in fleet.iot_nodes), fleet.completed_tasks),
            )

    def test_progress(self):
        random.seed(42)
        fleet = build(10, 100, 200)
        for _ in range(100):
            before = fleet.completed_tasks
            fleet.step_simulation_frame()
            self.assertLessEqual(before, fleet.completed_tasks)
            self.assertLessEqual(fleet.completed_tasks, 200)
        self.assertEqual(fleet.completed_tasks, 200)

    def test_out_of_range(self):
        fleet = build(1, 1, 1)
        fleet.iot_nodes[0].radius = 0
        fleet.step_simulation_frame()
        self.assertEqual(fleet.completed_tasks, 0)
