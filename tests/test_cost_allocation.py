import unittest
import pandas as pd
from common.cost_allocation import split_cents, classify, allocate_months, summarize, recipients, export


def billing(*rows):
    return pd.DataFrame(rows, columns=["period", "unit", "cost_cents"])


class CostAllocationTests(unittest.TestCase):
    def setUp(self):
        self.d = billing(("2025-01-01","Product",20000),("2025-01-01","Engineering",10000),
                         ("2025-01-01","Shared Services",6000),("2025-01-01",None,700),
                         ("2025-02-01","Product",10000),("2025-02-01","Engineering",30000),
                         ("2025-02-01","Shared Services",-4000))

    def test_weighted_cents(self):
        self.assertEqual(split_cents(100, {"A":1,"B":2}), {"A":33,"B":67})

    def test_deterministic_ties(self):
        self.assertEqual(split_cents(2, {"C":1,"B":1,"A":1}), {"A":1,"B":1,"C":0})

    def test_negative_credit(self):
        self.assertEqual(split_cents(-101, {"A":1,"B":1}), {"A":-51,"B":-50})

    def test_zero_weights(self):
        self.assertEqual(split_cents(5, {"A":0,"B":2}), {"A":0,"B":5})
        with self.assertRaises(ValueError):
            split_cents(1, {"A":0})

    def test_bad_weights(self):
        for w in [-1,float("nan"),float("inf"),"invalid"]:
            with self.subTest(weight=w), self.assertRaises(ValueError):
                split_cents(1, {"A":w})

    def test_monthly_weighted(self):
        d,a=allocate_months(self.d)
        self.assertEqual(d.query("period=='2025-01' and unit=='Product'").shared_cents.item(),4000)
        self.assertEqual(d.query("period=='2025-02' and unit=='Product'").shared_cents.item(),-1000)
        self.assertEqual(a.variance_cents.tolist(),[0,0])
        self.assertEqual(a.source_cents.sum(),self.d.cost_cents.sum())

    def test_equal(self):
        d,a=allocate_months(self.d,"Equal split")
        self.assertEqual(d.query("period=='2025-01' and unit=='Engineering'").shared_cents.item(),3000)
        self.assertEqual(d.query("period=='2025-02' and unit=='Engineering'").shared_cents.item(),-2000)

    def test_custom(self):
        d,a=allocate_months(self.d,"Custom weights",{"Product":3,"Engineering":1})
        self.assertEqual(d.query("period=='2025-01' and unit=='Product'").shared_cents.item(),4500)
        self.assertEqual(d.query("period=='2025-02' and unit=='Product'").shared_cents.item(),-3000)
        self.assertTrue(a.variance_cents.eq(0).all())

    def test_custom_all_zero_retained(self):
        d,a=allocate_months(self.d,"Custom weights",{"Product":0,"Engineering":0})
        self.assertEqual(a.retained_cents.tolist(),[6000,-4000])
        self.assertTrue(a.shared_distributed_cents.eq(0).all())
        self.assertTrue(a.variance_cents.eq(0).all())

    def test_custom_coverage(self):
        with self.assertRaises(ValueError):
            allocate_months(self.d,"Custom weights",{"Product":1})
        with self.assertRaises(ValueError):
            allocate_months(self.d,"Custom weights",{"Product":1,"Engineering":1,"Unknown":1})

    def test_no_named_recipients(self):
        d,a=allocate_months(billing(("2025-01-01","Shared Services",500),("2025-01-01","unknown",200)))
        self.assertEqual(set(d.kind),{"Retained shared","Unassigned"})
        self.assertEqual(d.total_cents.sum(),700)

    def test_no_positive_direct_spend(self):
        d,a=allocate_months(billing(("2025-01-01","Product",-500),("2025-01-01","Shared Services",300)))
        self.assertEqual(a.retained_cents.item(),300)
        self.assertEqual(a.variance_cents.item(),0)

    def test_negative_direct_gets_no_weight(self):
        d,a=allocate_months(billing(("2025-01-01","Product",-100),("2025-01-01","Engineering",100),("2025-01-01","Shared Services",50)))
        self.assertEqual(d.query("unit=='Product'").shared_cents.item(),0)
        self.assertEqual(d.query("unit=='Engineering'").shared_cents.item(),50)

    def test_unassigned_separate_and_classification(self):
        self.assertEqual(recipients(self.d),["Engineering","Product"])
        self.assertEqual(classify(" SHARED SERVICES "),("Shared pool","Shared Services"))
        self.assertEqual(classify(""),("Unassigned","Unassigned ownership"))
        d,a=allocate_months(self.d)
        self.assertEqual(d.query("kind=='Unassigned'").unassigned_cents.item(),700)

    def test_unknown_only(self):
        d,a=allocate_months(billing(("2025-01-01",None,500)))
        self.assertEqual(d.kind.tolist(),["Unassigned"])
        self.assertEqual(a.variance_cents.item(),0)

    def test_absent_month_equal_recipient(self):
        d,a=allocate_months(billing(("2025-01-01","A",200),("2025-01-01","Shared Services",100),
                                    ("2025-02-01","B",200)), "Equal split")
        self.assertEqual(d.query("unit=='B' and period=='2025-01'").shared_cents.item(),50)

    def test_no_rounding_drift_and_exports(self):
        d,a=allocate_months(self.d)
        s=summarize(d)
        self.assertEqual(s.total_cents.sum(),self.d.cost_cents.sum())
        e=export(a,"USD","Direct cost weighted","Effective cost","2025-01-01","2025-02-28",["AWS","Azure"])
        self.assertEqual(e.variance.tolist(),["0.00","0.00"])
        self.assertEqual(e.providers.tolist(),["AWS, Azure"]*2)
        self.assertEqual(e.source_cents.tolist(),[36700,36000])

    def test_invalid_billing(self):
        for data in [billing(),billing(("2025-01-01","A",1.2)),billing((None,"A",10))]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                allocate_months(data)

    def test_duplicates_grouped_and_zero_pool(self):
        d,a=allocate_months(billing(("2025-01-01","A",30),("2025-01-01","A",20),
                                    ("2025-01-01","Shared Services",10),("2025-01-01"," shared services ",-10)))
        self.assertEqual(d.total_cents.tolist(),[50])
        self.assertEqual(a.shared_pool_cents.item(),0)

    def test_exact_many_cases(self):
        for total in range(-20,21):
            for weights in [{"A":1,"B":2,"C":3},{"A":0,"B":0.25,"C":1.75}]:
                parts=split_cents(total,weights)
                self.assertEqual(sum(parts.values()),total)
                self.assertTrue(all(v*total>=0 for v in parts.values()))


if __name__=="__main__":
    unittest.main()
