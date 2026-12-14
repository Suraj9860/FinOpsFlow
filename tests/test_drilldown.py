import unittest
from common.drilldown import narrow, concentration

class DrilldownTests(unittest.TestCase):
    def test_parameters(self):
        ctx=(' WHERE BillingCurrency=?',('USD',),1,'USD')
        result=narrow(ctx,'ServiceName',["a' OR 1=1",'EC2'])
        self.assertEqual(result[0],' WHERE BillingCurrency=? AND ServiceName IN (?,?)')
        self.assertEqual(result[1],('USD',"a' OR 1=1",'EC2'))
        self.assertEqual(narrow(ctx,'RegionName',[]),ctx)
    def test_invalid_dimension(self):
        with self.assertRaises(ValueError): narrow(('',(),1,'USD'),'bad', ['x'])
    def test_concentration(self):
        self.assertAlmostEqual(concentration([60,30,10,-50],2),90)
        self.assertIsNone(concentration([0,-1]))
