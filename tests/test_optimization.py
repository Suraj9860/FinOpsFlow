import unittest

import pandas as pd

from common.optimization import levers, optimization_summary


class OptimizationTests(unittest.TestCase):
    def test_levers_estimate_savings_from_known_service_classes(self):
        frame = pd.DataFrame(
            {
                "ServiceName": ["EC2", "S3", "Unclassified"],
                "BilledCost": [100.0, 50.0, 25.0],
                "EffectiveCost": [90.0, 45.0, 25.0],
            }
        )

        result = levers(frame).set_index("class")

        self.assertAlmostEqual(result.loc["compute", "estimated_savings"], 30.0)
        self.assertAlmostEqual(result.loc["storage", "estimated_savings"], 10.0)
        self.assertAlmostEqual(result.loc["compute", "share_of_spend"], 100 / 175 * 100)

    def test_no_known_service_classes_returns_empty_lever_table(self):
        frame = pd.DataFrame(
            {
                "ServiceName": ["Unclassified"],
                "BilledCost": [25.0],
                "EffectiveCost": [25.0],
            }
        )

        self.assertEqual(list(levers(frame).columns), [
            "class", "lever", "base_spend", "rate", "estimated_savings", "share_of_spend",
        ])
        self.assertEqual(optimization_summary(frame)["potential"], 0.0)


if __name__ == "__main__":
    unittest.main()
