import unittest
from decimal import Decimal
from io import BytesIO
import pandas as pd
import pyarrow.parquet as pq
from common.billing_import import read_file, mapping_defaults, normalize, parse_money

class BillingImportTests(unittest.TestCase):
    def setUp(self):
        self.data=b'ChargePeriodStart,Provider,ServiceName,BillingCurrency,BilledCost,EffectiveCost\n2025-01-01,AWS,EC2,USD,12.25,10.25\n2025-01-02T23:30:00-02:00,Azure,VM,USD,-1.25,-1.25\n'
        self.df=read_file(self.data,'bill.csv')
    def test_normalize_and_signed_cost(self):
        table,s=normalize(self.df,mapping_defaults(self.df.columns))
        self.assertEqual(s['rows'],2)
        self.assertEqual(s['totals']['USD']['effective'],'9.00')
        self.assertEqual(table.to_pydict()['ChargePeriodStart'][1].isoformat(),'2025-01-03')
        self.assertEqual(s['unknown_fields']['BusinessUnit'],2)
        self.assertEqual(table.to_pydict()['BilledCost'][0],Decimal('12.25'))
    def test_duplicates_preserved(self):
        frame=pd.concat([self.df,self.df],ignore_index=True)
        table,summary=normalize(frame,mapping_defaults(frame.columns))
        self.assertEqual(table.num_rows,4)
        self.assertEqual(summary['duplicate_rows'],2)
    def test_missing_and_subcent_rejected(self):
        for invalid in ('0.001','NaN','Infinity','abc'):
            with self.assertRaises(ValueError):parse_money(invalid)
        with self.assertRaises(ValueError):normalize(self.df, {})
    def test_manual_mapping_and_parquet(self):
        f=self.df.rename(columns={'Provider':'Cloud'})
        m=mapping_defaults(f.columns); m['ProviderName']='Cloud'
        table,_=normalize(f,m)
        buff=BytesIO();pq.write_table(table,buff)
        raw=read_file(buff.getvalue(),'normalized.parquet')
        result,_=normalize(raw,mapping_defaults(raw.columns))
        self.assertEqual(table,result)
    def test_invalid_currency(self):
        f=self.df.copy();f.loc[0,'BillingCurrency']='US Dollar'
        with self.assertRaises(ValueError):normalize(f,mapping_defaults(f.columns))
