import unittest
from datetime import date
import pandas as pd
from common.period_metrics import previous_window, growth_percent, complete_months

class PeriodTests(unittest.TestCase):
    def test_window(self):
        self.assertEqual(previous_window(date(2025,3,1),date(2025,3,31)),(date(2025,1,29),date(2025,2,28)))
    def test_growth(self):
        self.assertAlmostEqual(growth_percent(110,100),10)
        self.assertIsNone(growth_percent(100,0))
        self.assertIsNone(growth_percent(100,-1))
    def test_partial_month(self):
        df=pd.DataFrame({'category':pd.to_datetime(['2025-01-01','2025-02-01','2025-03-01'])})
        self.assertEqual(len(complete_months(df,date(2025,1,2),date(2025,3,30))),1)
