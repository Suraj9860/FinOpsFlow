import unittest
from datetime import date
import duckdb
import pandas as pd
from common.interactive_analytics import (
    ORDERS, bucket_windows, category_details, chart_categories, provider_figure,
    provider_observations, provider_totals, rank_categories, rank_figure, scope_key,
    provider_recommendation,
)


class InteractiveAnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.ctx=(" WHERE BillingCurrency=? AND ChargePeriodStart BETWEEN ? AND ? AND ProviderName IN (?,?)",
                  ("USD",date(2025,1,1),date(2025,1,3),"AWS","Azure"),"revision","USD")
        self.con=duckdb.connect(":memory:")
        self.con.execute("""CREATE TABLE billing(ChargePeriodStart DATE,
            BillingCurrency VARCHAR, ProviderName VARCHAR, ServiceName VARCHAR,
            RegionName VARCHAR, BusinessUnit VARCHAR, ResourceId VARCHAR,
            ChargeCategory VARCHAR, BilledCost DECIMAL(12,2),EffectiveCost DECIMAL(12,2))""")
        self.con.executemany("INSERT INTO billing VALUES (?,?,?,?,?,?,?,?,?,?)",[
            ("2025-01-01","USD","AWS","EC2","East","IT","A","Usage",12,10),
            ("2025-01-01","USD","AWS","EC2","East","IT","A","Credit",-3,-4),
            ("2025-01-03","USD","AWS","S3","West","IT","B","Usage",8,7),
            ("2025-01-02","USD","Azure","VM","East","Sales","V","Credit",-9,-9),
            ("2025-01-01","EUR","AWS","EC2","East","IT","A","Usage",99,99),
            ("2025-01-01","USD","GCP","VM","East","Sales","V","Usage",200,200),
        ])
        self.calls=[]
    def tearDown(self):
        self.con.close()
    def query(self,sql,params,revision):
        self.assertEqual(revision,"revision")
        self.calls.append((sql,params))
        return self.con.execute(sql,params).df()

    def test_daily_windows_and_leap_month_clipping(self):
        g,w=bucket_windows(date(2025,1,1),date(2025,1,3))
        self.assertEqual(g,"day")
        self.assertEqual([x[1] for x in w],[1,1,1])
        g,w=bucket_windows(date(2024,1,20),date(2024,4,9))
        self.assertEqual(g,"month")
        self.assertEqual([x[1] for x in w],[12,29,31,9])
    def test_long_ranges_are_yearly_and_bounded(self):
        g,w=bucket_windows(date(2010,7,1),date(2025,2,1))
        self.assertEqual(g,"year")
        self.assertEqual(w[0][1],184)
        self.assertEqual(w[-1][1],32)
        with self.assertRaises(ValueError):bucket_windows(date(1900,1,1),date(2025,1,1))
    def test_reversed_range_rejected(self):
        with self.assertRaises(ValueError):bucket_windows(date(2025,2,1),date(2025,1,1))
    def test_provider_observations_signed_and_missing(self):
        g,data=provider_observations(self.ctx,self.query,["AWS","Azure"])
        self.assertEqual(g,"day")
        self.assertEqual(len(data),6)
        aws=data[data.provider.eq("AWS")]
        self.assertEqual(aws.effective.iloc[0],6)
        self.assertTrue(pd.isna(aws.effective.iloc[1]))
        azure=data[data.provider.eq("Azure")]
        self.assertEqual(azure.effective.iloc[1],-9)
        self.assertEqual(len(self.calls),1)
    def test_provider_totals_scope_and_counts(self):
        _,data=provider_observations(self.ctx,self.query,["AWS","Azure"])
        totals=provider_totals(data).set_index("provider")
        self.assertEqual(totals.loc["AWS","effective"],13)
        self.assertEqual(totals.loc["Azure","effective"],-9)
        self.assertEqual(totals.loc["AWS","observed_days"],2)
        self.assertEqual(totals.loc["AWS","records"],3)
        self.assertEqual(totals.loc["AWS","expected_days"],3)
        lead,incomplete=provider_recommendation(totals.reset_index(),"effective")
        self.assertEqual(lead.provider,"AWS")
        self.assertEqual(set(incomplete),{"AWS","Azure"})
    def test_never_observed_provider_unavailable(self):
        ctx=(self.ctx[0],("USD",date(2025,1,1),date(2025,1,1),"AWS","Azure"),"revision","USD")
        _,data=provider_observations(ctx,self.query,["Azure"])
        total=provider_totals(data).iloc[0]
        self.assertTrue(pd.isna(total.effective))
        self.assertEqual(total.records,0)
        self.assertIsNone(provider_recommendation(provider_totals(data),"effective")[0])
    def test_provider_basis_selection_and_figure_gaps(self):
        g,data=provider_observations(self.ctx,self.query,["AWS","Azure"])
        fig=provider_figure(data,g,"billed","USD")
        self.assertEqual(list(fig.data[0].y),[9,None,8])
        self.assertFalse(fig.data[0].connectgaps)
        self.assertEqual(len(fig.data),2)
        self.assertIn("days observed",fig.data[0].hovertemplate)
        self.assertEqual(fig.data[1].y[1],-9)
    def test_provider_scope_is_validated_before_query(self):
        for chosen in ([],["GCP"],["AWS","bad"]):
            with self.assertRaises(ValueError):provider_observations(self.ctx,self.query,chosen)
        self.assertEqual(self.calls,[])
    def test_scope_keys_change_with_revisions_dates_and_options(self):
        a=scope_key(self.ctx,"Services")
        self.assertNotEqual(a,scope_key(self.ctx,"Regions"))
        self.assertNotEqual(a,scope_key((*self.ctx[:2],"next","USD"),"Services"))
        self.assertEqual(a,scope_key(self.ctx,"Services"))
    def test_signed_ranking_and_deterministic_ties(self):
        data=pd.DataFrame({"category":["z","a","b","c"],"effective":[5,5,-20,0],"billed":[6,5,-19,0],"records":[1,1,2,1]})
        _,high=rank_categories(data,"effective",ORDERS[0],2)
        self.assertEqual(high.category.tolist(),["a","z"])
        _,absolute=rank_categories(data,"effective",ORDERS[1],2)
        self.assertEqual(absolute.category.tolist(),["b","a"])
        _,low=rank_categories(data,"effective",ORDERS[2],2)
        self.assertEqual(low.category.tolist(),["b","c"])
        fig=rank_figure(absolute,"effective","USD","Services")
        self.assertEqual(list(fig.data[0].x),[-20,5])
        self.assertEqual(list(fig.data[0].customdata[0]),["b",2])
    def test_selected_chart_labels_not_point_indices(self):
        event={"selection":{"points":[{"customdata":["b",2],"point_index":99},{"customdata":["bad",1]},
                                      {"customdata":["b",2]},{"customdata":["a",1]}]}}
        self.assertEqual(chart_categories(event,["a","b"]),("b","a"))
        self.assertEqual(chart_categories({},["a"]),())
    def test_detail_queries_respect_currency_date_provider_category(self):
        result,detail=category_details(self.ctx,self.query,"ServiceName",["EC2"])
        self.assertEqual(detail,"RegionName")
        self.assertEqual(result.effective.sum(),6)
        self.assertEqual(result.records.sum(),2)
        self.assertEqual(result.provider.tolist(),["AWS"])
        self.assertEqual(self.calls[0][1][-1],"EC2")
    def test_detail_charge_categories_and_injection_are_safe(self):
        result,detail=category_details(self.ctx,self.query,"ChargeCategory",["Credit"])
        self.assertEqual(result.effective.sum(),-13)
        self.assertEqual(detail,"ServiceName")
        result,_=category_details(self.ctx,self.query,"ServiceName",["EC2' OR 1=1 --"])
        self.assertTrue(result.empty)
        with self.assertRaises(ValueError):category_details(self.ctx,self.query,"ServiceName; DROP TABLE billing",["EC2"])
        with self.assertRaises(ValueError):category_details(self.ctx,self.query,"ServiceName",[])


if __name__=="__main__":unittest.main()
