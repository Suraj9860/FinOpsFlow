import sqlite3
import unittest
from collections import namedtuple
from datetime import date, timedelta
from decimal import Decimal

from common.cost_variance import (
    CoverageError, as_money, bridge, cents, comparison_months, drivers,
    load_comparison, month_end, percent_change, previous_month, totals,
)


class ExactSum:
    """Use fixed-point sums in the SQLite test harness, not floating point."""
    def __init__(self):
        self.total = Decimal(0)
    def step(self, value):
        self.total += Decimal(str(value))
    def finalize(self):
        return str(self.total)


class Rows:
    """Minimal query-result adapter matching the warehouse's .itertuples API."""
    def __init__(self, cursor):
        Row = namedtuple("Row", [desc[0] for desc in cursor.description])
        self.rows = [Row(*r) for r in cursor.fetchall()]
    def itertuples(self, index=False):
        return iter(self.rows)


class VarianceMathTests(unittest.TestCase):
    def test_full_month_choices(self):
        self.assertEqual(comparison_months(date(2025,1,1), date(2025,3,31)),
                         [date(2025,2,1), date(2025,3,1)])

    def test_partial_months_excluded(self):
        self.assertEqual(comparison_months(date(2025,1,2), date(2025,4,1)), [date(2025,3,1)])
        self.assertEqual(comparison_months(date(2025,1,2), date(2025,2,28)), [])

    def test_year_rollover_and_leap(self):
        self.assertEqual(previous_month(date(2025,1,1)), date(2024,12,1))
        self.assertEqual(month_end(date(2024,2,1)), date(2024,2,29))
        self.assertEqual(comparison_months(date(2024,12,1), date(2025,1,31)), [date(2025,1,1)])

    def test_exact_signed_cents(self):
        self.assertEqual(cents("-12.34"), -1234)
        self.assertEqual(as_money(-1234), Decimal("-12.34"))
        with self.assertRaises(ValueError):
            cents("0.001")
        with self.assertRaises(ValueError):
            cents("NaN")

    def test_zero_and_negative_baseline(self):
        self.assertIsNone(percent_change(0, 100))
        self.assertIsNone(percent_change(-100, 100))
        self.assertEqual(percent_change(100, 133), Decimal("33.00"))

    def test_signed_bridge_and_missing_categories(self):
        rows = drivers({"A": (100, 2), "B": (200, 3), "Credit": (-40, 1)},
                       {"A": (150, 3), "C": (100, 1), "Credit": (-60, 1)})
        self.assertEqual(totals(rows), (260, 190, 150, -220))
        by_cat = {r["category"]: r for r in rows}
        self.assertEqual(by_cat["C"]["presence"], "Newly observed")
        self.assertEqual(by_cat["B"]["presence"], "No longer observed")
        self.assertEqual(by_cat["Credit"]["change_cents"], -20)
        self.assertIsNone(by_cat["Credit"]["change_pct"])

    def test_zero_net_does_not_mean_absence(self):
        row = drivers({"A": (0, 2)}, {"A": (50, 1)})[0]
        self.assertEqual(row["presence"], "Observed both months")

    def test_chart_keeps_both_omitted_directions(self):
        rows = drivers({x: (100, 1) for x in "ABCD"},
                       {"A": (300, 1), "B": (130, 1), "C": (20, 1), "D": (110, 1)})
        moves = bridge(rows, limit=1)
        self.assertEqual(moves, [("A", 200), ("Other increases (2)", 40), ("Other decreases (1)", -80)])
        self.assertEqual(sum(v for _, v in moves), totals(rows)[1] - totals(rows)[0])

    def test_no_movement(self):
        rows = drivers({"Storage": (22, 2)}, {"Storage": (22, 1)})
        self.assertEqual(bridge(rows), [])
        self.assertEqual(totals(rows), (22, 22, 0, 0))

    def test_invalid_missing_records(self):
        with self.assertRaises(ValueError):
            drivers({"A": (1, 0)}, {})


class VarianceQueryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.create_aggregate("SUM", 1, ExactSum)
        self.db.execute("""CREATE TABLE billing (
            ChargePeriodStart TEXT, ProviderName TEXT, ServiceName TEXT,
            RegionName TEXT, BusinessUnit TEXT, BillingCurrency TEXT,
            BilledCost TEXT, EffectiveCost TEXT)""")
        records = []
        d = date(2025,1,1)
        while d <= date(2025,2,28):
            for provider in ("AWS", "Azure"):
                service = "Compute" if provider == "AWS" else "Storage"
                effective = "10.00" if d.month == 1 else "12.00"
                records.append((d.isoformat(), provider, service, "US", "Engineering",
                                "USD", "20.00", effective))
            records.append((d.isoformat(), "AWS", "Compute", "US", "Engineering",
                            "EUR", "999.99", "999.99"))
            d += timedelta(days=1)
        self.db.executemany("INSERT INTO billing VALUES (?,?,?,?,?,?,?,?)", records)
        self.ctx = (" WHERE BillingCurrency=? AND ChargePeriodStart BETWEEN ? AND ? "
                    "AND ProviderName IN (?,?)",
                    ("USD", date(2025,1,1), date(2025,2,28), "AWS", "Azure"), 17, "USD")
        self.month = date(2025,2,1)

    def query(self, sql, params, rev):
        self.assertEqual(rev, 17)
        return Rows(self.db.execute(sql, [p.isoformat() if isinstance(p, date) else p for p in params]))

    def test_same_scope_and_exact_totals(self):
        rows = load_comparison(self.ctx, self.month, "ServiceName", "EffectiveCost", self.query)
        self.assertEqual(totals(rows), (62000, 67200, 5200, 0))
        self.assertEqual(sum(r["prior_records"] for r in rows), 62)
        self.assertEqual(sum(r["current_records"] for r in rows), 56)

    def test_billed_cost_switch_and_all_dimensions(self):
        for dim in ("ServiceName", "ProviderName", "RegionName", "BusinessUnit"):
            with self.subTest(dim=dim):
                rows = load_comparison(self.ctx, self.month, dim, "BilledCost", self.query)
                self.assertEqual(totals(rows), (124000, 112000, 0, -12000))

    def test_missing_provider_day_blocks_comparison(self):
        self.db.execute("DELETE FROM billing WHERE ProviderName='Azure' AND ChargePeriodStart='2025-02-10'")
        with self.assertRaisesRegex(CoverageError, "Azure: 27/28 days"):
            load_comparison(self.ctx, self.month, "ServiceName", "EffectiveCost", self.query)

    def test_missing_entire_provider_blocks_comparison(self):
        self.db.execute("DELETE FROM billing WHERE ProviderName='Azure' AND ChargePeriodStart LIKE '2025-02-%'")
        with self.assertRaisesRegex(CoverageError, "Azure: 0/28 days"):
            load_comparison(self.ctx, self.month, "ServiceName", "EffectiveCost", self.query)

    def test_invalid_fields_and_partial_pair_rejected(self):
        for dim,basis,month in (("bad", "BilledCost", self.month),
                                ("ServiceName", "bad", self.month),
                                ("ServiceName", "EffectiveCost", date(2025,3,1))):
            with self.subTest(dim=dim,basis=basis,month=month), self.assertRaises(ValueError):
                load_comparison(self.ctx, month, dim, basis, self.query)

    def test_single_provider_selection(self):
        ctx=(" WHERE BillingCurrency=? AND ChargePeriodStart BETWEEN ? AND ? AND ProviderName IN (?)",
             ("USD",date(2025,1,1),date(2025,2,28),"AWS"),17,"USD")
        rows=load_comparison(ctx,self.month,"ServiceName","EffectiveCost",self.query)
        self.assertEqual(totals(rows),(31000,33600,2600,0))

    def test_mismatched_rollup_rejected(self):
        def faulty(sql, params, rev):
            result = self.query(sql, params, rev)
            if "AS category" in sql:
                result.rows[0] = result.rows[0]._replace(cost="0.00")
            return result
        with self.assertRaisesRegex(ValueError, "Category totals"):
            load_comparison(self.ctx, self.month, "ServiceName", "EffectiveCost", faulty)


if __name__ == "__main__":
    unittest.main()
