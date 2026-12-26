import unittest
from datetime import datetime, timedelta
from main import feeder, scenario, solve
class TwinTests(unittest.TestCase):
    def test_normal_and_downstream_outage(self):
        normal = feeder(1.0, "none")
        self.assertTrue(all(normal["live"]))
        self.assertAlmostEqual(normal["unserved_mw"], 0.0)
        fault = feeder(1.0, "1-2")
        self.assertEqual(fault["live"], [True, False, True])
        self.assertEqual(fault["voltages"][2], 0.0)
        self.assertAlmostEqual(fault["unserved_mw"], 0.07)
        self.assertTrue(any("outage" in a for a in fault["alerts"]))
    def test_upstream_outage_and_overload(self):
        fault = feeder(1.0, "0-1")
        self.assertFalse(any(fault["live"]))
        self.assertAlmostEqual(fault["unserved_mw"], 0.2)
        self.assertTrue(feeder(10.0, "none")["alerts"])
    def test_shift_conserves_energy(self):
        data = [(datetime(2020, 1, 1) + timedelta(hours=i), 1 + (i % 24) / 24) for i in range(80)]
        _, _, predicted, shifted, hi, lo, amount = scenario(data, [0, 1, 0, 0, 0, 0], [24])
        self.assertAlmostEqual(sum(predicted), sum(shifted))
        self.assertLessEqual(max(shifted), max(predicted))
        self.assertGreater(amount, 0)
        self.assertAlmostEqual(predicted[hi] - shifted[hi], amount)
        self.assertAlmostEqual(shifted[lo] - predicted[lo], amount)
    def test_linear_solver(self):
        x = solve([[2.0, 1.0], [1.0, 3.0]], [5.0, 6.0])
        self.assertAlmostEqual(x[0], 1.8)
        self.assertAlmostEqual(x[1], 1.4)
if __name__ == "__main__":
    unittest.main()
    