
import unittest
from datetime import date
from common.budget_monitoring import budget_rows


class BudgetTests(unittest.TestCase):

    def test_full_month(self):
        r = budget_rows({}, date(2025, 1, 1),
                        date(2025, 1, 31), 310000)
        self.assertEqual(r[0]["Budget cents"], 310000)

    def test_partial_month(self):
        r = budget_rows({}, date(2025, 1, 1),
                        date(2025, 1, 10), 310000)
        self.assertEqual(r[0]["Budget cents"], 100000)

    def test_missing_data(self):
        r = budget_rows({}, date(2025, 1, 1),
                        date(2025, 1, 1), 310000)
        self.assertEqual(r[0]["Status"], "Incomplete data")

    def test_overspending(self):
        day = date(2025, 1, 1)
        r = budget_rows({day: 20000}, day, day, 310000)
        self.assertEqual(r[0]["Status"], "Over budget")

    def test_warning(self):
        day = date(2025, 1, 1)
        r = budget_rows({day: 9000}, day, day, 310000)
        self.assertEqual(r[0]["Status"], "Warning")

    def test_credit(self):
        day = date(2025, 1, 1)
        r = budget_rows({day: -500}, day, day, 310000)
        self.assertEqual(r[0]["Actual cents"], -500)

    def test_invalid_budget(self):
        day = date(2025, 1, 1)
        with self.assertRaises(ValueError):
            budget_rows({}, day, day, 0)
