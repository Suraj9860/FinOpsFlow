import unittest
import numpy as np
import pandas as pd
from unittest.mock import patch
from common.anomaly_detection import (
    build_features, detect, report, walk_forward, isolation_forest_status,
    MLUnavailableError,
)

ML_READY, ML_PROBLEM = isolation_forest_status()
REQUIRES_ML = unittest.skipUnless(ML_READY, "Isolation Forest unavailable: " + str(ML_PROBLEM))


def billing(values, start="2025-01-01"):
    return pd.DataFrame({"day":pd.date_range(start,periods=len(values),freq="D"),"cost":values})


class AnomalyDetectionTests(unittest.TestCase):
    def test_warmup(self):
        d=detect(billing([100]*20),"Robust baseline")
        self.assertTrue((~d.evaluated.iloc[:14]).all())
        self.assertTrue(d.evaluated.iloc[14:].all())
        self.assertFalse(d.flag.any())

    def test_flat_cost_spike(self):
        d=detect(billing([100]*40+[500]),"Robust baseline")
        self.assertTrue(d.flag.iloc[-1])
        self.assertEqual(d.baseline.iloc[-1],100)
        self.assertEqual(d.delta.iloc[-1],400)
        self.assertEqual(d.reason.iloc[-1],"Robust threshold")

    def test_negative_credit(self):
        b=billing([100]*40+[-500])
        self.assertFalse(detect(b,"Robust baseline").flag.iloc[-1])
        d=detect(b,"Robust baseline",direction="Increases and decreases")
        self.assertTrue(d.flag.iloc[-1])
        self.assertEqual(d.direction.iloc[-1],"Decrease")
        self.assertEqual(d.delta.iloc[-1],-600)

    def test_minimum_difference(self):
        d=detect(billing([100]*40+[500]),"Robust baseline",minimum_delta=401)
        self.assertFalse(d.flag.iloc[-1])

    def test_same_weekday_seasonality(self):
        b=billing([100,100,100,100,100,300,300]*9)
        d=detect(b,"Robust baseline")
        self.assertEqual(d.baseline.iloc[-1],300)
        self.assertEqual(d.baseline_method.iloc[-1],"Same weekday (56 days)")
        self.assertFalse(d.flag.iloc[-7:].any())

    def test_no_lookahead_in_baseline(self):
        b=billing([100]*50+[1000]*5)
        a=build_features(b.iloc[:50])
        z=build_features(b).iloc[:50]
        pd.testing.assert_frame_equal(a,z)

    def test_missing_days_not_zero(self):
        b=billing([100]*45).drop(index=[31,42])
        d=build_features(b)
        self.assertEqual(len(d),43)
        self.assertTrue(pd.isna(d.loc[d.day.eq(b.day.loc[32]),"relative_daily_change"].item()))

    def test_sparse_history(self):
        b=billing([100]*80).iloc[::12]
        d=detect(b,"Robust baseline")
        self.assertFalse(d.evaluated.any())
        self.assertFalse(d.flag.any())

    def test_bad_input(self):
        for b in [pd.DataFrame({"foo":[]}),billing([100,float("nan")]),billing([100,float("inf")]),
                  pd.DataFrame({"day":["2025-01-01"]*2,"cost":[1,2]})]:
            with self.subTest(b=b),self.assertRaises(ValueError):
                build_features(b)

    def test_bad_policy(self):
        b=billing([100]*20)
        for kw in [dict(method="bad"),dict(direction="bad"),dict(threshold=0),dict(minimum_delta=-1),
                   dict(contamination=.5)]:
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                detect(b,**kw)

    def test_zero_baseline(self):
        d=detect(billing([0]*40+[100]),"Robust baseline")
        self.assertTrue(np.isfinite(d.robust_score.iloc[-1]))
        self.assertTrue(d.flag.iloc[-1])

    @REQUIRES_ML
    def test_ml_short_history(self):
        d=detect(billing([100]*35),"Isolation Forest")
        self.assertFalse(d.evaluated.any())
        self.assertFalse(d.flag.any())

    @REQUIRES_ML
    def test_ml_score_and_training_cutoff(self):
        rng=np.random.default_rng(24)
        b=billing(list(100+rng.normal(0,2,95))+[500])
        d=detect(b,"Isolation Forest",contamination=.05)
        active=d[d.evaluated]
        self.assertGreater(len(active),30)
        self.assertTrue((active.ml_training_through<active.day).all())
        self.assertTrue(active.ml_training_rows.ge(28).all())
        self.assertTrue(d.ml_score.iloc[-1]<0)
        self.assertTrue(d.flag.iloc[-1])

    @REQUIRES_ML
    def test_ml_prefix_causality(self):
        rng=np.random.default_rng(24)
        b=billing(100+rng.normal(0,3,80))
        a=detect(b.iloc[:70],"Isolation Forest")
        z=detect(b,"Isolation Forest").iloc[:70]
        pd.testing.assert_frame_equal(a,z)

    @REQUIRES_ML
    def test_combined_policy(self):
        rng=np.random.default_rng(42)
        d=detect(billing(list(100+rng.normal(0,2,70))+[500]))
        self.assertTrue(d.flag.iloc[-1])
        self.assertTrue((d.flag==(d.ml_flag|d.robust_flag)).all())

    def test_report_contains_policy(self):
        d=detect(billing([100]*40+[500]),"Robust baseline")
        out=report(d[d.flag],"USD","AWS","Effective cost","Robust baseline",3.5,.05,
                   "Increases only",0,"2025-01-01","2025-02-10",["AWS"])
        self.assertEqual(out.currency.item(),"USD")
        self.assertEqual(out.detection_method.item(),"Robust baseline")
        self.assertEqual(out.data_provenance.item(),"Synthetic development billing")
        self.assertEqual(out.delta.item(),400)

    def test_robust_only_does_not_require_ml_library(self):
        with patch("common.anomaly_detection._load_isolation_forest",
                   side_effect=AssertionError("ML import must not run")):
            d = detect(billing([100]*40+[500]),"Robust baseline")
        self.assertTrue(d.flag.iloc[-1])
        self.assertTrue(d.ml_score.isna().all())

    def test_requested_ml_unavailable_is_explicit(self):
        with patch("common.anomaly_detection._load_isolation_forest",
                   return_value=(None, "simulated dependency failure")):
            self.assertFalse(isolation_forest_status()[0])
            for mode in ("Isolation Forest", "Combined (either)"):
                with self.subTest(mode=mode), self.assertRaises(MLUnavailableError):
                    detect(billing([100]*80),mode)

    def test_robust_only_not_ml_scored(self):
        d=detect(billing([100]*80),"Robust baseline")
        self.assertTrue(d.ml_score.isna().all())
        self.assertEqual(d.ml_training_rows.sum(),0)


if __name__=="__main__":
    unittest.main()
