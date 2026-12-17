import unittest
import math
import pandas as pd
from common.unit_economics import daily_economics, summarize, totals, monthly_changes, export_table, cents

def billing(days, costs=100):
    return pd.DataFrame({"day":pd.to_datetime(days), "cost":costs})

class UnitEconomicsTests(unittest.TestCase):
    def setUp(self):
        self.d = billing(pd.date_range("2025-01-01","2025-03-31"), 100.01)

    def test_reconciles_to_cent(self):
        result=daily_economics(self.d,2)
        self.assertTrue((result.cost_cents==result.premium_cost_cents+result.standard_cost_cents).all())
        self.assertEqual(result.cost_cents.sum(),900090)

    def test_allocation_intensity(self):
        r=totals(daily_economics(self.d,2))
        self.assertGreater(r.cost_per_premium_day,r.cost_per_standard_day)
        self.assertAlmostEqual(r.cost_per_premium_day/r.cost_per_standard_day,2,places=3)

    def test_equal_intensity(self):
        r=totals(daily_economics(self.d,1))
        self.assertAlmostEqual(r.cost_per_premium_day,r.cost_per_standard_day,places=5)

    def test_signed_credit(self):
        r=daily_economics(billing(["2025-01-01"],-25.01))
        self.assertEqual(r.cost_cents.iloc[0],-2501)
        self.assertLess(r.premium_cost_cents.iloc[0],0)
        self.assertEqual((r.premium_cost_cents+r.standard_cost_cents).iloc[0],-2501)

    def test_weighted_ratio(self):
        r=daily_economics(billing(["2025-01-01","2025-12-31"],[100,700]))
        s=totals(r)
        expected=800/r.active.sum()
        self.assertAlmostEqual(s.cost_per_active_day,expected)

    def test_api_scaling(self):
        r=totals(daily_economics(self.d))
        self.assertAlmostEqual(r.cost_per_1000_calls, 1000*(r.cost_cents/100)/r.api_calls)

    def test_monthly_sum(self):
        r=daily_economics(self.d)
        s=summarize(r,"Monthly")
        self.assertEqual(len(s),3)
        self.assertTrue(s.complete.all())
        self.assertEqual(s.cost_cents.sum(),r.cost_cents.sum())

    def test_weekly_partial_period(self):
        s=summarize(daily_economics(self.d),"Weekly")
        self.assertFalse(bool(s.complete.iloc[0]))
        self.assertEqual(s.observed_days.sum(),90)

    def test_missing_day_marks_incomplete(self):
        d=self.d[self.d.day!=pd.Timestamp("2025-03-01")]
        s=summarize(daily_economics(d),"Monthly")
        self.assertFalse(bool(s.complete.iloc[-1]))
        self.assertEqual(s.observed_days.iloc[-1],30)

    def test_monthly_change(self):
        r=daily_economics(self.d)
        last=monthly_changes(r)
        self.assertEqual(last[0].month,2)
        self.assertEqual(last[1].month,3)
        self.assertTrue(math.isfinite(last[2]["cost_per_active_day"]))

    def test_no_nonconsecutive_month_comparison(self):
        d=self.d[self.d.day.dt.month!=2]
        self.assertIsNone(monthly_changes(daily_economics(d)))

    def test_no_baseline_growth(self):
        d=self.d.copy()
        d.loc[d.day.dt.month==2,"cost"]=0
        self.assertIsNone(monthly_changes(daily_economics(d))[2]["cost_per_active_day"])

    def test_invalid_input(self):
        for multiplier in [0,6,float("nan")]:
            with self.assertRaises(ValueError):
                daily_economics(self.d,multiplier)
        with self.assertRaises(ValueError):
            daily_economics(self.d,premium_price=-2)
        with self.assertRaises(ValueError):
            daily_economics(billing(["2026-01-01"]))
        with self.assertRaises(ValueError):
            daily_economics(billing(["2025-01-01","2025-01-01"]))

    def test_export_preserves_metadata_and_revenue_scope(self):
        d=summarize(daily_economics(self.d),"Monthly")
        e=export_table(d,"EUR",["AWS"],2,revenue_enabled=False)
        self.assertNotIn("premium_revenue", e)
        self.assertEqual(e.billing_currency.iloc[0],"EUR")
        self.assertEqual(e.selected_providers.iloc[0],"AWS")
        full=export_table(d,"USD",["AWS","Azure","GCP"],2,revenue_enabled=True)
        self.assertIn("premium_cloud_contribution",full)
        self.assertAlmostEqual(full.cost.sum(),9000.90)
        self.assertAlmostEqual(full.premium_cloud_contribution.sum(),
                               full.premium_revenue.sum()-full.premium_cost.sum())

    def test_currency_rounding(self):
        self.assertEqual(cents("1.005"),101)
        self.assertEqual(cents("-1.005"),-101)
