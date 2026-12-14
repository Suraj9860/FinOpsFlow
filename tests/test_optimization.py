import unittest
from decimal import Decimal
from common.optimization import scenario, growth
class OptimizationTests(unittest.TestCase):
    def test_scenario(self): self.assertEqual(scenario(123.45,10),Decimal('12.34'))
    def test_invalid(self):
        with self.assertRaises(ValueError): scenario(-1,10)
    def test_growth(self):
        self.assertEqual(growth(120,100),20)
        self.assertIsNone(growth(10,0))
