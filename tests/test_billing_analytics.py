"""Tests for billing service cost and unit economics summaries."""

import unittest

import pandas as pd

from dashboards.billing_common import service_cost_breakdown


class ServiceCostBreakdownTests(unittest.TestCase):
    def test_summarizes_service_cost_share_and_unit_costs(self) -> None:
        billing = pd.DataFrame(
            {
                "ServiceName": ["Compute", "Compute", "Storage"],
                "EffectiveCost": [30.0, 10.0, 20.0],
                "ResourceId": ["vm-1", "vm-2", "disk-1"],
            }
        )

        result = service_cost_breakdown(billing).set_index("ServiceName")

        self.assertEqual(list(result.index), ["Compute", "Storage"])
        self.assertEqual(result.loc["Compute", "Resources"], 2)
        self.assertEqual(result.loc["Compute", "Records"], 2)
        self.assertAlmostEqual(result.loc["Compute", "Share"], 2 / 3)
        self.assertAlmostEqual(result.loc["Compute", "CostPerResource"], 20.0)
        self.assertAlmostEqual(result.loc["Compute", "CostPerRecord"], 20.0)
        self.assertAlmostEqual(result["Share"].sum(), 1.0)

    def test_empty_billing_returns_expected_columns(self) -> None:
        result = service_cost_breakdown(
            pd.DataFrame(columns=["ServiceName", "EffectiveCost", "ResourceId"])
        )

        self.assertTrue(result.empty)
        self.assertEqual(
            list(result.columns),
            [
                "ServiceName",
                "EffectiveCost",
                "Resources",
                "Records",
                "Share",
                "CostPerResource",
                "CostPerRecord",
            ],
        )


if __name__ == "__main__":
    unittest.main()
