import unittest
from common.optimization import recommendation, priority_band
from common.drilldown import concentration
class RefinementTests(unittest.TestCase):
    def test_service_types(self):
        for service, word in [('EC2','CPU'),('S3','lifecycle'),('Azure SQL','database'),('CloudFront','traffic'),('BigQuery','partitioning'),('Lambda','invocation')]:
            self.assertIn(word,recommendation(service))
    def test_bands(self):
        self.assertEqual([priority_band(x) for x in [0,4.99,5,9.99,10]],['Low','Low','Medium','Medium','High'])
    def test_concentration(self):
        self.assertEqual(concentration([10,20,-5],1),100*20/30)
