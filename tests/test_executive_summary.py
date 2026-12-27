import unittest
from datetime import date
from pathlib import Path
import duckdb
from common.executive_summary import calculate,has_coverage
from common.premium_theme import quote_for,QUOTES
import pandas as pd

class ExecutiveTests(unittest.TestCase):
    def test_scope_and_monthly_scenario(self):
        with duckdb.connect(':memory:') as con:
            con.execute("""CREATE TABLE billing AS SELECT d::DATE AS ChargePeriodStart,
                        'AWS' AS ProviderName,'USD' AS BillingCurrency,'EC2' AS ServiceName,
                        100::DECIMAL(20,2) AS EffectiveCost
                        FROM generate_series(DATE '2024-10-01',DATE '2025-03-31',INTERVAL '1 day') AS t(d)""")
            def query(sql,params,rev):return con.execute(sql,list(params)).df()
            ctx=(' WHERE BillingCurrency=? AND ChargePeriodStart BETWEEN ? AND ? AND ProviderName IN (?)',
                 ('USD',date(2025,1,1),date(2025,3,31),'AWS'),0,'USD')
            r=calculate(ctx,query,10,10000)
            self.assertEqual(r['total'],9000)
            self.assertEqual(r['savings'],310)
            self.assertEqual(r['utilization'],90)
            self.assertEqual(len(r['projection']),3)
            self.assertEqual(r['flagged'],0)
    def test_missing_provider_coverage(self):
        df=pd.DataFrame({'provider':['AWS'],'day':[pd.Timestamp('2025-01-01')]})
        self.assertFalse(has_coverage(df,['AWS','Azure'],date(2025,1,1),date(2025,1,1)))
    def test_daily_quote(self):
        a=date(2025,1,1);b=date(2025,1,2)
        self.assertIn(quote_for(a),QUOTES);self.assertNotEqual(quote_for(a),quote_for(b))
