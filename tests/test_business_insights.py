import csv
import io
import json
import unittest
from datetime import date
from types import SimpleNamespace
from decimal import Decimal

import pandas as pd
from common.business_insights import (
    FIELDS, PAGES, amount, pct, executive_insights, cloud_insights, unit_insights,
    allocation_insights, anomaly_insights, optimization_insights, finding,
    make_report, combine_reports, csv_report,
)
from common.optimization_planner import plan


def text(rows):
    return " ".join(" ".join(str(x) for x in row.values()) for row in rows)


class InsightsTests(unittest.TestCase):
    def test_financial_formatting_and_invalid_denominator(self):
        self.assertEqual(amount(512.2,"USD"),"USD 512.20")
        self.assertEqual(amount(float("nan"),"USD"),"N/A")
        self.assertEqual(pct(25,100),25)
        self.assertIsNone(pct(4,0))
        self.assertIsNone(pct(4,-5))

    def test_executive_positive_provider_share_and_partial_month(self):
        k=SimpleNamespace(records=3,effective=100,billed=110)
        providers=pd.DataFrame({"category":["AWS","Azure","Credit"],"effective":[80,40,-20]})
        services=pd.DataFrame({"category":["EC2","SQL"],"effective":[80,20]})
        months=pd.DataFrame({"category":pd.to_datetime(["2025-01-01","2025-02-01"]),"effective":[30,70]})
        result=text(executive_insights(k,providers,services,months,"USD"))
        self.assertIn("66.67%",result)
        self.assertIn("Edge months may be partial",result)
        self.assertIn("not verified savings",result)
        self.assertIn("EC2",result)

    def test_executive_credit_only(self):
        k=SimpleNamespace(records=1,effective=-3,billed=-3)
        df=pd.DataFrame({"category":["AWS"],"effective":[-3]})
        months=pd.DataFrame({"category":pd.to_datetime(["2025-01-01"]),"effective":[-3]})
        self.assertIn("No provider has positive",text(executive_insights(k,df,df,months,"USD")))

    def test_cloud_follows_billed_or_effective_measure(self):
        r=pd.DataFrame({"provider":["A","B","C"],"service":["Compute","SQL","Credit"],
                        "resource":["r1","r2","r3"],"effective":[90,10,-5],"billed":[30,80,-5]})
        eff=text(cloud_insights(r,"effective","USD"))
        billed=text(cloud_insights(r,"billed","USD"))
        self.assertIn("A / Compute / r1",eff)
        self.assertIn("B / SQL / r2",billed)
        self.assertIn("USD 105.00",billed)
        self.assertIn("USD 95.00",eff)

    def test_cloud_credit_only(self):
        r=pd.DataFrame({"provider":["A"],"service":["S"],"resource":["R"],"effective":[-10]})
        self.assertIn("No positive net resource groups",text(cloud_insights(r,"effective","USD")))

    def unit_fixture(self):
        return SimpleNamespace(observed_days=59,cost_per_active_day=.25,cost_per_premium_day=.5,
            cost_per_standard_day=.2,cost_per_1000_calls=5.95,premium_revenue_cents=500000,
            premium_cost_cents=100000)

    def test_unit_modeled_cost_and_available_revenue(self):
        s=self.unit_fixture()
        comp=(date(2025,1,1),date(2025,2,1),{"cost_per_active_day":-2.5})
        result=text(unit_insights(s,comp,"USD",59,True,True))
        self.assertIn("USD 0.2500",result)
        self.assertIn("-2.50%",result)
        self.assertIn("USD 4,000.00",result)
        self.assertIn("not profit",result)

    def test_unit_partial_scope_suppresses_revenue(self):
        result=text(unit_insights(self.unit_fixture(),None,"USD",60,False,False))
        self.assertIn("partial provider cost scope",result)
        self.assertNotIn("premium revenue less",result)
        self.assertIn("Trend comparison unavailable",result)

    def test_allocation_signed_retained_and_unassigned(self):
        summary=pd.DataFrame({"kind":["Business unit","Business unit","Unassigned"],
                              "unit":["Engineering","Product","Unassigned"],"total_cents":[10000,5000,0]})
        audit=pd.DataFrame({"source_cents":[10000,5000],"shared_pool_cents":[3000,-1000],
            "shared_distributed_cents":[2000,0],"retained_cents":[1000,-1000],
            "unassigned_cents":[100,-100],"variance_cents":[0,0]})
        result=text(allocation_insights(summary,audit,"USD","Equal split"))
        self.assertIn("Engineering",result)
        self.assertIn("2 month(s) with nonzero retained amounts",result)
        self.assertIn("2/2",result)
        self.assertIn("Equal split",result)

    def test_allocation_variance_is_not_hidden(self):
        summary=pd.DataFrame({"kind":["Business unit"],"unit":["Engineering"],"total_cents":[1]})
        audit=pd.DataFrame({"source_cents":[1],"shared_pool_cents":[0],"shared_distributed_cents":[0],
                           "retained_cents":[0],"unassigned_cents":[0],"variance_cents":[1]})
        self.assertIn("0/1",text(allocation_insights(summary,audit,"USD","Custom weights")))

    def test_anomaly_signed_largest_absolute_deviation(self):
        d=pd.DataFrame({"day":pd.to_datetime(["2025-01-01","2025-01-02","2025-01-03"]),
                         "evaluated":[True,True,False],"delta":[12,-20,0]})
        result=text(anomaly_insights(d,d.iloc[:2],4,"USD","Robust baseline"))
        self.assertIn("2025-01-02",result)
        self.assertIn("USD -20.00",result)
        self.assertIn("2 of 3 observed days",result)
        self.assertIn("not recoverable losses",result)

    def test_no_anomaly_and_no_evaluation(self):
        d=pd.DataFrame({"evaluated":[False],"delta":[0]})
        result=text(anomaly_insights(d,d.iloc[:0],2,"USD","Robust baseline"))
        self.assertIn("No flagged days",result)
        self.assertIn("not evidence",result)
        self.assertNotIn("0.00% of evaluated",result)

    def test_optimization_reflects_selected_month_and_rates(self):
        s=pd.DataFrame({"provider":["AWS","Azure"],"service":["EC2","SQL"],"cost":[200,300]})
        rows,summary=plan({("AWS","EC2"):20000,("Azure","SQL"):30000},{("AWS","EC2"):50,("Azure","SQL"):10},5000)
        result=text(optimization_insights(s,(date(2025,12,1),"Billed cost",rows,summary),"USD"))
        self.assertIn("Dec 2025 billed cost",result)
        self.assertIn("USD 130.00",result)
        self.assertIn("AWS / EC2",result)
        self.assertIn("0.38 months",result)
        self.assertIn("not a forecast",result)

    def test_optimization_no_scenario_and_zero_rate(self):
        s=pd.DataFrame({"provider":["AWS"],"service":["EC2"],"cost":[100]})
        self.assertIn("Scenario not available",text(optimization_insights(s,None,"USD")))
        rows,summary=plan({("AWS","EC2"):10000},{("AWS","EC2"):0},0)
        result=text(optimization_insights(s,(date(2025,1,1),"Effective cost",rows,summary),"USD"))
        self.assertIn("no finite payback",result)
        self.assertNotIn("Highest modeled reduction",result)


class ReportingTests(unittest.TestCase):
    def setUp(self):
        self.params=("USD",date(2025,1,1),date(2025,12,31),"AWS","Azure")
        self.row=finding("Finding","Observation","Action","Impact")

    def report(self,page,revision=10,scope=None):
        return make_report(page,self.params,revision,"Effective cost",scope or {},[self.row],"2026-12-23T00:00:00+00:00")

    def test_each_page_uses_uniform_schema(self):
        for page in PAGES:
            with self.subTest(page=page):
                r=self.report(page)[0]
                self.assertEqual(set(r),set(FIELDS))
                self.assertEqual(r["dashboard"],page)
                self.assertEqual(r["providers"],"AWS, Azure")
                self.assertEqual(r["currency"],"USD")

    def test_metadata_serializes_assumptions(self):
        r=self.report(PAGES[1],scope={"service":"EC2","rates":[10,20]})[0]
        self.assertEqual(json.loads(r["scope_and_assumptions"])["rates"],[10,20])
        self.assertEqual(r["period_start"],"2025-01-01")

    def test_combined_reports_omit_old_revision(self):
        snapshots={PAGES[0]:self.report(PAGES[0]),PAGES[1]:self.report(PAGES[1],9)}
        self.assertEqual(combine_reports(snapshots,10),snapshots[PAGES[0]])

    def test_combined_preserves_different_filters_and_order(self):
        p2=("EUR",date(2025,9,1),date(2025,9,30),"GCP")
        s2=make_report(PAGES[2],p2,10,"Effective cost",{"partial":True},[self.row])
        rows=combine_reports({PAGES[2]:s2,PAGES[0]:self.report(PAGES[0])},10)
        self.assertEqual([r["currency"] for r in rows],["USD","EUR"])
        self.assertEqual(rows[1]["providers"],"GCP")

    def test_csv_exact_schema_and_formula_sanitization(self):
        row=self.report(PAGES[0])[0]
        row["finding"]="=1+1"
        row["business_insight"]="Some, quoted text\nNew line"
        decoded=csv_report([row]).decode("utf-8-sig")
        reader=csv.DictReader(io.StringIO(decoded))
        result=next(reader)
        self.assertEqual(tuple(reader.fieldnames),FIELDS)
        self.assertEqual(result["finding"],"'=1+1")
        self.assertEqual(result["business_insight"],row["business_insight"])

    def test_invalid_or_empty_page_rejected(self):
        for page,rows in (("Fake",[self.row]),(PAGES[0],[])):
            with self.assertRaises(ValueError):
                make_report(page,self.params,10,"Effective cost",{},rows)


if __name__=="__main__":
    unittest.main()
