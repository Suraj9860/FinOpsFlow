import unittest
from datetime import date
from common.smart_periods import (PRESETS, preset_range, previous_dates,
    comparison_params, change_percent, complete_provider_coverage, period_label)

class SmartPeriodsTests(unittest.TestCase):
    def setUp(self):
        self.lo=date(2025,1,1)
        self.hi=date(2025,12,31)

    def test_all(self):
        self.assertEqual(preset_range(PRESETS[0],self.lo,self.hi),(self.lo,self.hi))

    def test_rolling_inclusive(self):
        for n in (7,30,90):
            s,e=preset_range(f"Last {n} days",self.lo,self.hi)
            self.assertEqual((e-s).days+1,n)
            self.assertEqual(e,self.hi)

    def test_short_dataset(self):
        lo=date(2025,12,27)
        self.assertEqual(preset_range("Last 90 days",lo,self.hi),(lo,self.hi))

    def test_latest_calendar_periods(self):
        hi=date(2025,8,17)
        for name,start in (("Latest month", date(2025,8,1)),
                           ("Latest quarter",date(2025,7,1)),
                           ("Latest year",date(2025,1,1))):
            self.assertEqual(preset_range(name,self.lo,hi),(start,hi))

    def test_leap_day_and_year_boundary(self):
        s,e=preset_range("Last 7 days", date(2023,12,15),date(2024,1,3))
        self.assertEqual(s,date(2023,12,28))
        self.assertEqual(previous_dates(date(2024,3,1),date(2024,3,1)),
                         (date(2024,2,29),date(2024,2,29)))

    def test_invalid(self):
        for name in ("Bad preset","Custom dates"):
            with self.assertRaises(ValueError): preset_range(name,self.lo,self.hi)
        with self.assertRaises(ValueError): preset_range("Latest month",self.hi,self.lo)
        with self.assertRaises(ValueError): previous_dates(self.hi,self.lo)

    def test_prior_is_adjacent_equal_length(self):
        s,e=date(2025,12,1),date(2025,12,31)
        a,b=previous_dates(s,e)
        self.assertEqual(b,date(2025,11,30))
        self.assertEqual((b-a).days,(e-s).days)

    def test_params_keep_scope(self):
        p=("USD",date(2025,12,1),date(2025,12,30),"AWS","EC2")
        self.assertEqual(comparison_params(p),("USD",date(2025,11,1),date(2025,11,30),"AWS","EC2"))

    def test_percent_direction(self):
        self.assertAlmostEqual(change_percent(120,100),20)
        self.assertAlmostEqual(change_percent(80,100),-20)
        self.assertEqual(change_percent(100,100),0)
        self.assertEqual(change_percent(-100,100),-200)

    def test_invalid_baseline(self):
        for b in (None,0,-1,float("nan"),float("inf"),"bad"):
            self.assertIsNone(change_percent(10,b))
        self.assertIsNone(change_percent(float("nan"),10))

    def test_coverage_strict(self):
        self.assertTrue(complete_provider_coverage([("AWS",30),("GCP",30)],["AWS","GCP"],30))
        self.assertFalse(complete_provider_coverage([("AWS",30),("GCP",29)],["AWS","GCP"],30))
        self.assertFalse(complete_provider_coverage([("AWS",30)],["AWS","GCP"],30))
        self.assertFalse(complete_provider_coverage([],[],30))
        self.assertFalse(complete_provider_coverage([("AWS",0)],["AWS"],0))

    def test_date_label(self):
        self.assertEqual(period_label(self.lo,self.hi),"01 Jan 2025 – 31 Dec 2025")

class FilterStateTests(unittest.TestCase):
    def test_manual_range_clamps_only_on_bounds_change(self):
        from common.smart_periods import resolve_dates
        lo,hi=date(2025,3,1),date(2025,4,30)
        self.assertEqual(resolve_dates("Custom dates",(date(2025,1,1),date(2025,12,31)),lo,hi),(lo,hi))
        self.assertEqual(resolve_dates("Custom dates",(date(2025,3,15),),lo,hi),(date(2025,3,15),))
        self.assertEqual(resolve_dates("Custom dates",(),lo,hi),())
        self.assertEqual(resolve_dates("Last 7 days",(lo,),lo,hi),(date(2025,4,24),hi))

    def test_reset_only_billing_scope_and_drill(self):
        from common.smart_periods import reset_state
        state={"currency050_demo":"EUR","providers050_demoEUR":["AWS"],"dates052_demo_EUR":(date(2025,1,1),date(2025,1,2)),
               "preset052_demo_EUR":"Custom dates","drill_ServiceName":["EC2"],
               "appearance050":"Light","active_dataset050":"Imported","finops049_actions":{"action":1},"executive_rate050":18,
               "preset052_other_USD":"Last 30 days"}
        reset_state(state,"demo",("USD","EUR"),"USD")
        self.assertEqual(state["currency050_demo"],"USD")
        self.assertFalse(any(k in state for k in ("providers050_demoEUR","dates052_demo_EUR","preset052_demo_EUR","drill_ServiceName")))
        self.assertEqual(state["appearance050"],"Light")
        self.assertEqual(state["active_dataset050"],"Imported")
        self.assertEqual(state["finops049_actions"],{"action":1})
        self.assertEqual(state["executive_rate050"],18)
        self.assertEqual(state["preset052_other_USD"],"Last 30 days")

if __name__=="__main__": unittest.main()
