import unittest
from decimal import Decimal
from common.optimization import scenario, growth, priority_band, recommendation

class StabilityTests(unittest.TestCase):
    def test_scenario_zero(self): self.assertEqual(scenario(100,0), Decimal('0.00'))
    def test_scenario_full(self): self.assertEqual(scenario(100,100), Decimal('100.00'))
    def test_scenario_known(self): self.assertEqual(scenario('1533437.22',10), Decimal('153343.72'))
    def test_scenario_invalid(self):
        with self.assertRaises(ValueError): scenario(100,101)
    def test_growth_zero_base(self): self.assertIsNone(growth(100,0))
    def test_growth_negative(self): self.assertEqual(growth(80,100),-20)
    def test_priority_boundaries(self):
        self.assertEqual([priority_band(x) for x in (0,4.99,5,9.99,10)], ['Low','Low','Medium','Medium','High'])
    def test_storage_recommendation(self): self.assertIn('lifecycle',recommendation('S3'))
    def test_database_recommendation(self): self.assertIn('database',recommendation('Azure SQL'))
