import unittest
from datetime import date, timedelta
from decimal import Decimal
from common.budget_forecast import (
    complete_months, latest_consecutive, forecast, backtest, budget_rows, next_month,
)


def history(values, year=2025, month=1):
    d = date(year, month, 1)
    rows = []
    for value in values:
        rows.append((d, Decimal(str(value))))
        d = next_month(d)
    return rows


def daily(start, end, amount=10):
    return [(start + timedelta(days=i), amount) for i in range((end-start).days+1)]


class BudgetForecastTests(unittest.TestCase):
    def test_complete_months(self):
        rows = daily(date(2025,1,1), date(2025,3,15))
        self.assertEqual(complete_months(rows, date(2025,1,1), date(2025,3,15)),
                         history([310,280]))

    def test_partial_start_excluded(self):
        rows = daily(date(2025,1,1),date(2025,3,31))
        self.assertEqual(complete_months(rows,date(2025,1,2),date(2025,3,31)),
                         history([280,310],month=2))

    def test_missing_day_excludes_month(self):
        rows = daily(date(2025,1,1),date(2025,3,31))
        rows = [(d,c) for d,c in rows if d != date(2025,2,10)]
        self.assertEqual(complete_months(rows,date(2025,1,1),date(2025,3,31)),
                         [(date(2025,1,1),Decimal(310)),(date(2025,3,1),Decimal(310))])

    def test_leap_year(self):
        rows = daily(date(2024,2,1),date(2024,2,29))
        self.assertEqual(complete_months(rows,date(2024,2,1),date(2024,2,29)),
                         [(date(2024,2,1), Decimal(290))])

    def test_duplicate_day_rejected(self):
        rows = [(date(2025,1,1), 12), (date(2025,1,1), 12)]
        with self.assertRaises(ValueError):
            complete_months(rows,date(2025,1,1),date(2025,1,31))

    def test_nonfinite_data_rejected(self):
        with self.assertRaises(ValueError):
            complete_months([(date(2025,1,1),float("nan"))],date(2025,1,1),date(2025,1,31))

    def test_gap_resets_history(self):
        months = history([10,20,30]) + history([40,50],month=5)
        self.assertEqual(latest_consecutive(months),history([40,50],month=5))
        self.assertEqual(forecast(months),[])

    def test_recent_three_mean(self):
        p = forecast(history([1000,100,200,300]),horizon=2)
        self.assertEqual(p,history([200,200],month=5))

    def test_trend(self):
        self.assertEqual(forecast(history([10,20,30,40,50,60]),horizon=2,method="trend"),
                         history([70,80],month=7))

    def test_trend_requires_six_months(self):
        self.assertEqual(forecast(history([10,20,30]),method="trend"),[])

    def test_scenario(self):
        self.assertEqual(forecast(history([100,100,100]),horizon=1,adjustment=10),
                         history([110],month=4))

    def test_signed_credit(self):
        self.assertEqual(forecast(history([-10,-20,-30]),horizon=1),
                         history([-20],month=4))

    def test_year_rollover(self):
        self.assertEqual(forecast(history([100,100,100],month=10),horizon=1),
                         history([100],year=2026))

    def test_budget_variance_and_boundary(self):
        r=budget_rows(history([100,120,80]),100)
        self.assertEqual([row[3] for row in r],[0,20,-20])
        self.assertEqual([row[4] for row in r],["Within budget","Over budget","Within budget"])

    def test_backtest_uses_prior_months(self):
        self.assertEqual(backtest(history([100,100,100,130]),"average"),(Decimal(30),1))

    def test_backtest_no_gap_bridge(self):
        self.assertEqual(backtest(history([100,100,100])+history([130],month=5),"average"),(None,0))

    def test_invalid_inputs(self):
        for kwargs in ({"horizon":0},{"horizon":7},{"method":"bad"},{"adjustment":60}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                forecast(history([10,20,30]),**kwargs)
        for b in (0,-1,float("inf"),.001):
            with self.subTest(b=b), self.assertRaises(ValueError):
                budget_rows(history([1]),b)


if __name__ == "__main__":
    unittest.main()
