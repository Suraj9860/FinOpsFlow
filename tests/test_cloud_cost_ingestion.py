"""Tests for uploaded cloud-cost preprocessing and persistence."""

import tempfile
import unittest
from datetime import date
from pathlib import Path

import pandas as pd

import database
from utils.calculations import (
    aggregate_costs_by_category,
    aggregate_monthly_costs,
)


def cloud_cost_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "record_id": ["r-1", "r-2"],
            "date": ["2025-01-03", "2025-02-04"],
            "cloud_provider": ["AWS", "Azure"],
            "service": ["Compute", "Storage"],
            "department": ["Engineering", "Engineering"],
            "team": ["Platform", "Platform"],
            "project": ["FinOps", "FinOps"],
            "cost_usd": ["12.50", "7.00"],
        }
    )


class CloudCostIngestionTests(unittest.TestCase):
    def test_preprocessing_trims_fields_drops_blank_rows_and_ignores_extras(self) -> None:
        source = cloud_cost_frame()
        source.columns = [" " + column + " " for column in source.columns]
        source.loc[0, " cloud_provider "] = " AWS "
        source[" extra "] = ["ignored", "ignored"]
        source.loc[2] = [None] * len(source.columns)

        cleaned = database.preprocess_cloud_costs(source)

        self.assertEqual(len(cleaned), 2)
        self.assertEqual(list(cleaned.columns), database.CLOUD_COST_COLUMNS)
        self.assertEqual(cleaned.loc[0, "cloud_provider"], "AWS")
        self.assertEqual(cleaned.loc[0, "date"], date(2025, 1, 3))
        self.assertEqual(cleaned.loc[0, "cost_usd"], 12.5)

    def test_preprocessing_rejects_missing_columns_duplicate_ids_and_bad_costs(self) -> None:
        missing_column_frame = cloud_cost_frame().drop(columns=["team"])
        with self.assertRaisesRegex(ValueError, "missing required columns"):
            database.preprocess_cloud_costs(missing_column_frame)

        duplicate_ids = cloud_cost_frame()
        duplicate_ids.loc[1, "record_id"] = " r-1 "
        with self.assertRaisesRegex(ValueError, "duplicate record_id"):
            database.preprocess_cloud_costs(duplicate_ids)

        negative_cost = cloud_cost_frame()
        negative_cost.loc[0, "cost_usd"] = "-1"
        with self.assertRaisesRegex(ValueError, "finite non-negative"):
            database.preprocess_cloud_costs(negative_cost)

    def test_upload_replaces_cloud_costs_and_analysis_reconciles(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            db_path = Path(temporary_directory) / "cloud-costs.duckdb"
            loaded_rows = database.load_cloud_costs_frame(
                cloud_cost_frame(),
                db_path=db_path,
            )
            self.assertEqual(loaded_rows, 2)

            loaded = database.get_cloud_costs(db_path=db_path)
            self.assertAlmostEqual(float(loaded["cost_usd"].sum()), 19.5)
            provider_costs = aggregate_costs_by_category(loaded, "cloud_provider")
            monthly_costs = aggregate_monthly_costs(loaded)
            self.assertAlmostEqual(
                float(provider_costs["total_cloud_cost_usd"].sum()),
                float(monthly_costs["total_cloud_cost_usd"].sum()),
            )

            invalid_upload = cloud_cost_frame()
            invalid_upload.loc[0, "cost_usd"] = "-1"
            with self.assertRaises(ValueError):
                database.load_cloud_costs_frame(invalid_upload, db_path=db_path)
            self.assertEqual(len(database.get_cloud_costs(db_path=db_path)), 2)

    def test_billing_refresh_preserves_uploaded_cloud_costs(self) -> None:
        billing_frame = pd.DataFrame(
            {
                "ChargePeriodStart": ["2025-01-03"],
                "ProviderName": ["AWS"],
                "ServiceName": ["Compute"],
                "RegionName": ["us-east-1"],
                "ResourceId": ["instance-1"],
                "BillingCurrency": ["USD"],
                "BilledCost": [12.5],
                "EffectiveCost": [12.5],
                "ChargeCategory": ["Usage"],
                "BusinessUnit": ["Engineering"],
            }
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            db_path = Path(temporary_directory) / "cloud-costs.duckdb"
            billing_path = Path(temporary_directory) / "billing.csv"
            billing_frame.to_csv(billing_path, index=False)
            database.load_cloud_costs_frame(cloud_cost_frame(), db_path=db_path)

            database.load_billing_data(billing_path=billing_path, db_path=db_path)

            self.assertEqual(len(database.get_cloud_costs(db_path=db_path)), 2)


if __name__ == "__main__":
    unittest.main()
