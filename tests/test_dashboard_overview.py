"""Tests for presentation choices that prevent misleading summary charts."""
import unittest
import pandas as pd
from common.dashboard_overview import distribution_chart, flagged_distribution, trend_chart

class DashboardOverviewTests(unittest.TestCase):
    def test_positive_distribution_reconciles(self):
        fig=distribution_chart(["AWS","Azure","GCP"],[100,150,250],"USD","Cloud mix")
        self.assertEqual(fig.data[0].type,"pie")
        self.assertEqual(sum(fig.data[0].values),500)
    def test_signed_and_zero_distributions_use_bars(self):
        for values in ([100,-20],[0,0],[-100,-20]):
            fig=distribution_chart(["AWS","Azure"],values,"USD","Signed mix")
            self.assertEqual(fig.data[0].type,"bar")
            self.assertEqual(list(fig.data[0].y),list(values))
    def test_empty_distribution_no_invented_data(self):
        fig=distribution_chart([],[],"USD","Cloud mix")
        self.assertEqual(len(fig.data),0)
        self.assertIn("No matching",fig.layout.annotations[0].text)
    def test_flag_priorities_and_empty_state(self):
        flagged=pd.DataFrame({"severity":["Review","High review priority","Review"]})
        fig=flagged_distribution(flagged)
        self.assertEqual(sum(fig.data[0].values),3)
        self.assertEqual(dict(zip(fig.data[0].labels,fig.data[0].values)),{"Review":2,"High review priority":1})
        self.assertEqual(len(flagged_distribution(flagged.iloc[:0]).data),0)
    def test_trend_retains_signed_cost(self):
        fig=trend_chart(pd.to_datetime(["2025-01-01","2025-02-01"]),[42,-9],"USD","Monthly")
        self.assertEqual(list(fig.data[0].y),[42,-9])
