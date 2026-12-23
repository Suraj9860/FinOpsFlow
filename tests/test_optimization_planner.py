"""Unit and fixed-point SQL-contract tests for the optimization scenario planner."""
import sqlite3
import unittest
from datetime import date, timedelta
from decimal import Decimal
from collections import namedtuple

from common.optimization_planner import CoverageError, full_months, load_portfolio, plan


class ExactSum:
    def __init__(self):
        self.total = Decimal(0)
    def step(self, value):
        self.total += Decimal(str(value))
    def finalize(self):
        return str(self.total)


class Rows:
    def __init__(self, cursor):
        row = namedtuple("Row", [col[0] for col in cursor.description])
        self.rows = [row(*r) for r in cursor.fetchall()]
    def itertuples(self, index=False):
        return iter(self.rows)


class ScenarioTests(unittest.TestCase):
    def setUp(self):
        self.groups = {("AWS","EC2"):10000,("Azure","SQL"):20000,
                       ("GCP","Compute"):25000,("AWS","Credit adjustment"):-2000,
                       ("GCP","Zero"):0}

    def test_month_coverage_and_leap_day(self):
        self.assertEqual(full_months(date(2024,1,15),date(2024,3,2)), [date(2024,2,1)])
        self.assertEqual(full_months(date(2025,1,1),date(2025,1,31)), [date(2025,1,1)])
        self.assertEqual(full_months(date(2025,1,2),date(2025,1,31)), [])

    def test_portfolio_with_signed_credits_and_untouched_group(self):
        rows,s=plan(self.groups,{("AWS","EC2"):10,("Azure","SQL"):20})
        self.assertEqual(s["baseline_cents"],53000)
        self.assertEqual(s["selected_cents"],30000)
        self.assertEqual(s["unchanged_cents"],23000)
        self.assertEqual(s["monthly_reduction_cents"],5000)
        self.assertEqual(s["projected_monthly_cents"],48000)
        self.assertEqual(s["annualized_reduction_cents"],60000)
        self.assertEqual(s["annualized_projected_cents"],576000)
        self.assertEqual(rows[0]["provider"],"Azure")

    def test_same_service_names_distinct_providers(self):
        groups={("AWS","Storage"):10000,("Azure","Storage"):20000}
        rows,s=plan(groups,{("AWS","Storage"):10,("Azure","Storage"):15})
        self.assertEqual(len(rows),2)
        self.assertEqual(s["monthly_reduction_cents"],4000)

    def test_one_time_cost_and_payback(self):
        _,s=plan(self.groups,{("AWS","EC2"):10},implementation_cents=5500)
        self.assertEqual(s["payback_months"],Decimal("5.50"))
        self.assertEqual(s["first_year_net_benefit_cents"],6500)

    def test_first_year_negative_benefit(self):
        _,s=plan(self.groups,{("AWS","EC2"):10},implementation_cents=13000)
        self.assertEqual(s["first_year_net_benefit_cents"],-1000)

    def test_zero_reduction_has_no_payback(self):
        _,s=plan(self.groups,{("AWS","EC2"):0},implementation_cents=500)
        self.assertIsNone(s["payback_months"])
        self.assertEqual(s["first_year_net_benefit_cents"],-500)
        self.assertEqual(s["projected_monthly_cents"],53000)

    def test_empty_selection_unchanged(self):
        rows,s=plan(self.groups,{})
        self.assertEqual(rows,[])
        self.assertEqual(s["baseline_cents"],s["projected_monthly_cents"])

    def test_round_half_up_and_rate_limit(self):
        rows,s=plan({("AWS","EC2"):5},{("AWS","EC2"):50})
        self.assertEqual(rows[0]["reduction_cents"],3)
        self.assertEqual(s["annualized_reduction_cents"],36)

    def test_only_positive_groups_eligible(self):
        for k in [("AWS","Credit adjustment"),("GCP","Zero"),("Fake","Missing")]:
            with self.subTest(k=k),self.assertRaises(ValueError):
                plan(self.groups,{k:10})

    def test_invalid_rates_and_costs(self):
        for rate in (-1,51,float("inf"),float("nan")):
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                plan(self.groups,{("AWS","EC2"):rate})
        for cost in (-1,1.25):
            with self.subTest(cost=cost),self.assertRaises(ValueError):
                plan(self.groups,{},implementation_cents=cost)

    def test_negative_net_portfolio_preserved(self):
        rows,s=plan({("AWS","EC2"):100,("AWS","Credit"):-200},{("AWS","EC2"):50})
        self.assertEqual(s["projected_monthly_cents"],-150)
        self.assertEqual(s["annualized_projected_cents"],-1800)

    def test_stable_priority_on_ties(self):
        rows,_=plan({("Azure","SQL"):100,("AWS","EC2"):100},
                    {("Azure","SQL"):10,("AWS","EC2"):10})
        self.assertEqual([r["provider"] for r in rows],["AWS","Azure"])


class QueryTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.create_aggregate("SUM",1,ExactSum)
        self.db.execute("CREATE TABLE billing (ChargePeriodStart TEXT, ProviderName TEXT, ServiceName TEXT, BillingCurrency TEXT, BilledCost TEXT, EffectiveCost TEXT)")
        records=[]
        day=date(2025,2,1)
        while day.month==2:
            for provider,service,billed,effective in (("AWS","Compute","20.00","10.00"),
                                                       ("Azure","Compute","40.00","30.00"),
                                                       ("AWS","Credit","-2.00","-2.00")):
                records.append((day.isoformat(),provider,service,"USD",billed,effective))
            records.append((day.isoformat(),"AWS","Compute","EUR","999.00","999.00"))
            records.append((day.isoformat(),"GCP","Compute","USD","888.00","888.00"))
            day+=timedelta(days=1)
        self.db.executemany("INSERT INTO billing VALUES (?,?,?,?,?,?)",records)
        self.ctx=(" WHERE BillingCurrency=? AND ChargePeriodStart BETWEEN ? AND ? AND ProviderName IN (?,?)",
                  ("USD",date(2025,2,1),date(2025,2,28),"AWS","Azure"),7,"USD")
        self.month=date(2025,2,1)

    def query(self,sql,params,revision):
        self.assertEqual(revision,7)
        return Rows(self.db.execute(sql,[p.isoformat() if isinstance(p,date) else p for p in params]))

    def test_both_bases_and_scoped_portfolio(self):
        eff=load_portfolio(self.ctx,self.month,"EffectiveCost",self.query)
        self.assertEqual(eff,{("AWS","Compute"):28000,("Azure","Compute"):84000,("AWS","Credit"):-5600})
        billed=load_portfolio(self.ctx,self.month,"BilledCost",self.query)
        self.assertEqual(sum(billed.values()),162400)

    def test_incomplete_provider_month_rejected(self):
        self.db.execute("DELETE FROM billing WHERE ProviderName='Azure' AND ChargePeriodStart='2025-02-05'")
        with self.assertRaisesRegex(CoverageError,"Azure: 27/28"):
            load_portfolio(self.ctx,self.month,"EffectiveCost",self.query)

    def test_missing_whole_provider_rejected(self):
        self.db.execute("DELETE FROM billing WHERE ProviderName='Azure'")
        with self.assertRaisesRegex(CoverageError,"Azure: 0/28"):
            load_portfolio(self.ctx,self.month,"EffectiveCost",self.query)

    def test_single_provider_scope(self):
        ctx=(self.ctx[0].replace("IN (?,?)","IN (?)"),self.ctx[1][:-1],7,"USD")
        data=load_portfolio(ctx,self.month,"EffectiveCost",self.query)
        self.assertEqual(data,{("AWS","Compute"):28000,("AWS","Credit"):-5600})

    def test_reconciliation_failure(self):
        def bad(sql,params,revision):
            result=self.query(sql,params,revision)
            if "AS service" in sql:
                result.rows[0]=result.rows[0]._replace(cost="0.00")
            return result
        with self.assertRaisesRegex(ValueError,"do not reconcile"):
            load_portfolio(self.ctx,self.month,"EffectiveCost",bad)

    def test_unsupported_basis_and_outside_range(self):
        for month,basis in ((date(2025,1,1),"EffectiveCost"),(self.month,"BAD")):
            with self.subTest(month=month,basis=basis), self.assertRaises(ValueError):
                load_portfolio(self.ctx,month,basis,self.query)


if __name__ == "__main__":
    unittest.main()
