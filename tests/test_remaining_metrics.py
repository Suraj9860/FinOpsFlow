import unittest
import pandas as pd
from common.remaining_metrics import allocate, anomalies, telemetry
class Metrics(unittest.TestCase):
    def test_allocation(self):
        self.assertEqual(allocate({'A':100,'B':50,'Shared Services':30},{'A':1,'B':2}),{'A':110,'B':70})
    def test_negative(self):
        self.assertEqual(sum(allocate({'A':100,'Shared Services':-20},{'A':1}).values()),80)
    def test_weights(self):
        with self.assertRaises(ValueError): allocate({'A':1},{'A':0})
    def test_spike(self):
        d=pd.DataFrame({'day':pd.date_range('2025-01-01',periods=15),'cost':[10]*14+[50]}); self.assertEqual(anomalies(d).flag.sum(),1)
    def test_telemetry(self):
        t=telemetry(pd.date_range('2025-01-01',periods=2)); self.assertTrue((t.active>t.premium).all())
