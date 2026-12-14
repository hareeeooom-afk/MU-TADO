"""Exercise the public command line using isolated output files."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CommandTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "mutado", *args], capture_output=True, text=True
        )

    def test_seeded_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.csv"
            result = self.run_cli("--csv", path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(path.read_text(), Path("docs/example.csv").read_text())

    def test_existing_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.csv"
            path.write_text("prior results")
            self.assertEqual(self.run_cli("--csv", path).returncode, 2)
            self.assertEqual(path.read_text(), "prior results")

    def test_invalid_counts(self):
        for flag in ("--drones", "--nodes", "--tasks", "--ticks"):
            with self.subTest(flag=flag):
                result = self.run_cli(flag, "0")
                self.assertEqual(result.returncode, 2)
                self.assertIn("Counts must be positive", result.stderr)
