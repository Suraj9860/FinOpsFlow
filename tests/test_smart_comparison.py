"""Coverage/SQL tests for like-for-like cost comparisons."""
import unittest
from datetime import date
import duckdb
from common.smart_comparison import prior_period, delta_indicator

class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.con=duckdb.connect(":memory:")
        self.con.execute("""
            CREATE TABLE billing AS SELECT d::DATE AS ChargePeriodStart,
                       provider AS ProviderName, 'USD' AS BillingCurrency,
                       'EC2' AS ServiceName,
                       CASE WHEN d >= DATE '2025-02-01' THEN 120 ELSE 100 END AS EffectiveCost
                FROM generate_series(DATE '2025-01-01',DATE '2025-02-28',INTERVAL '1 day') AS t(d)
                CROSS JOIN (VALUES ('AWS'), ('Azure')) AS p(provider)
        """)
        self.where=" WHERE BillingCurrency=? AND ChargePeriodStart BETWEEN ? AND ? AND ProviderName IN (?,?)"
        self.params=("USD",date(2025,2,1),date(2025,2,28),"AWS","Azure")
        self.ctx=(self.where,self.params,"import:isolated","USD")
        self.calls=[]
    def tearDown(self): self.con.close()
    def query(self,sql,params,rev):
        self.assertEqual(rev,"import:isolated")
        self.calls.append((sql,params,rev))
        return self.con.execute(sql,list(params)).df()

    def test_same_scope_equal_length_and_cost_direction(self):
        prior=prior_period(self.ctx,self.query)
        self.assertTrue(prior.covered)
        self.assertEqual(prior.params,("USD",date(2025,1,4),date(2025,1,31),"AWS","Azure"))
        total_sql="SELECT SUM(EffectiveCost) AS cost FROM billing"+self.where
        current=self.query(total_sql,self.params,self.ctx[2]).cost.item()
        previous=self.query(total_sql,prior.params,self.ctx[2]).cost.item()
        self.assertEqual(prior.indicator(current,previous,True).text,"↑ 20.0% vs prior period")
        self.assertEqual(prior.indicator(current,previous,True).tone,"up-cost")

    def test_missing_previous_provider_day(self):
        self.con.execute("DELETE FROM billing WHERE ProviderName='AWS' AND ChargePeriodStart='2025-01-09'")
        prior=prior_period(self.ctx,self.query)
        self.assertFalse(prior.covered)
        self.assertEqual(prior.indicator(12,10).tone,"muted")

    def test_missing_selected_day(self):
        self.con.execute("DELETE FROM billing WHERE ProviderName='Azure' AND ChargePeriodStart='2025-02-10'")
        prior=prior_period(self.ctx,self.query)
        self.assertFalse(prior.covered)
        self.assertIn("Selected period",prior.reason)

    def test_drill_filter_preserved(self):
        sql=self.where+" AND ServiceName IN (?)"
        params=self.params+("EC2",)
        prior=prior_period((sql,params,self.ctx[2],"USD"),self.query,providers=self.params[3:])
        self.assertTrue(prior.covered)
        self.assertEqual(prior.params[-1],"EC2")
        self.assertIn("ServiceName IN (?)",self.calls[-1][0])
        missing=prior_period((sql,self.params+("Missing",),self.ctx[2],"USD"),self.query,providers=self.params[3:])
        self.assertFalse(missing.covered)

    def test_no_fake_growth_for_zero_negative_or_nonfinite_baseline(self):
        prior=prior_period(self.ctx,self.query)
        for baseline in (0,-10,float("nan"),None):
            self.assertEqual(prior.indicator(100,baseline).text,"Prior period unavailable")
        self.assertEqual(prior.indicator(80,100,True).tone,"down-cost")
        self.assertEqual(prior.indicator(80,100).tone,"neutral")
        self.assertEqual(prior.indicator(100,100).text,"0.0% vs prior period")
        self.assertIn("not comparable",prior.indicator(100,80,reason="Policy not comparable").detail)

    def test_executive_indicator_no_prior_history(self):
        self.assertEqual(delta_indicator(None,"01 Jan 2024 – 31 Dec 2024",True).tone,"muted")
        self.assertIn("2024",delta_indicator(None,"01 Jan 2024 – 31 Dec 2024").detail)

if __name__=="__main__": unittest.main()
