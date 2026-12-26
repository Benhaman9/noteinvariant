import unittest
from pathlib import Path
from noteinvariant.contract import load
from noteinvariant.engine import run

class PilotContracts(unittest.TestCase):
    def test_positive_and_negative_controls(self):
        folder=Path(__file__).resolve().parents[1]/"pilots/examples"
        pairs=(("pdf-export-contract.json","pdf-export-regression.json"),
               ("unique-cleanup.json","unique-cleanup-regression.json"),
               ("security-update-contract.json","security-update-regression.json"))
        for positive,negative in pairs:
            with self.subTest(case=positive):
                self.assertTrue(run(load(folder/positive))["passed"])
            with self.subTest(case=negative):
                result=run(load(folder/negative))
                self.assertFalse(result["passed"])
                self.assertTrue(any(result["changes"]["unexpected"].values()))
