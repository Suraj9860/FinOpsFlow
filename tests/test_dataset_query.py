import unittest
from unittest.mock import patch
import pandas as pd
from common.billing_import import normalize,mapping_defaults
from common import sql_analytics
from common.export_safety import safe_csv

class SessionDatasetTests(unittest.TestCase):
    def test_import_query_isolated_and_revision_checked(self):
        f=pd.DataFrame({'ChargePeriodStart':['2025-01-01'],'ProviderName':['AWS'],'ServiceName':['EC2'],'BillingCurrency':['USD'],'BilledCost':['9.25'],'EffectiveCost':['9.00']})
        t,_=normalize(f,mapping_defaults(f.columns))
        data={'table':t,'revision':'import:test'}
        with patch.object(sql_analytics,'selected_import',return_value=data):
            with patch.object(sql_analytics,'_demo_query',side_effect=AssertionError("Demo query should not run")):
                self.assertEqual(sql_analytics.query('select sum(EffectiveCost) as cost from billing',revision='import:test').cost.item(),9)
                with self.assertRaises(ValueError):sql_analytics.query('select * from billing',revision=0)
        with patch.object(sql_analytics,'selected_import',return_value=None):
            with self.assertRaises(ValueError):sql_analytics.query('select * from billing',revision='import:test')
    def test_export_preserves_signed_numbers_and_escapes_spreadsheet_formulas(self):
        with patch.object(sql_analytics,'provenance',return_value='Imported'):
            output=safe_csv(pd.DataFrame({'Name':['=HYPERLINK("x")'],'Cost':[-1.25]}))
        self.assertIn("'=HYPERLINK",output)
        self.assertIn(',-1.25,Imported',output)
