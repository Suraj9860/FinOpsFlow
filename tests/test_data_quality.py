import unittest
from datetime import date
from decimal import Decimal
import duckdb
from common.data_quality import analyze_quality, missing_intervals, provider_table, gap_table, QUALITY_NOTE

class DataQualityTests(unittest.TestCase):
    def setUp(self):
        self.con=duckdb.connect(':memory:')
        self.con.execute('CREATE TABLE billing(ChargePeriodStart DATE, ProviderName VARCHAR, BillingCurrency VARCHAR, BusinessUnit VARCHAR, EffectiveCost DECIMAL(20,2))')
        self.con.executemany('INSERT INTO billing VALUES (?,?,?,?,?)',[
            ('2025-01-01','AWS','USD','Unknown', '40.25'),
            ('2025-01-01','AWS','USD',None,'-40.25'),
            ('2025-01-03','AWS','USD','Shared Services','15.12'),
            ('2025-01-05','AWS','USD','Engineering','1.01'),
            ('2025-01-01','Azure','USD','  Unassigned  ','2.00'),
            ('2025-01-05','Azure','USD','Finance','5.00'),
            ('2025-01-05','AWS','EUR','Unknown','999.99'),
            ('2025-01-06','AWS','USD','Unknown','999.99'),
        ])
        self.ctx=(' WHERE BillingCurrency=? AND ChargePeriodStart BETWEEN ? AND ? AND ProviderName IN (?,?,?)',
                  ('USD',date(2025,1,1),date(2025,1,5),'AWS','Azure','GCP'),'import:test','USD')
        self.calls=0
    def tearDown(self):self.con.close()
    def query(self,sql,params,revision):
        self.assertEqual(revision,'import:test')
        self.calls+=1
        return self.con.execute(sql,list(params)).df()
    def test_gaps_and_missing_provider(self):
        q=analyze_quality(self.ctx,self.query)
        self.assertEqual(self.calls,1)
        self.assertEqual(q.observed_days,3)
        self.assertEqual(q.missing_days,2)
        self.assertEqual(q.missing_provider_days,10)
        self.assertEqual(q.charge_rows,6)
        self.assertEqual(q.gaps,((date(2025,1,2),date(2025,1,2)),(date(2025,1,4),date(2025,1,4))))
        self.assertEqual(q.provider_rows[2].missing_days,5)
        self.assertEqual(q.provider_rows[2].charge_rows,0)
        self.assertEqual(q.provider_rows[2].gaps,((date(2025,1,1),date(2025,1,5)),))
    def test_signed_unassigned_cost_preserves_offsets(self):
        q=analyze_quality(self.ctx,self.query)
        self.assertEqual(q.unassigned_rows,3)
        self.assertEqual(q.net_unassigned,Decimal('2.00'))
        self.assertEqual(q.provider_rows[0].net_unassigned,Decimal('0.00'))
        self.assertEqual(q.provider_rows[0].unassigned_rows,2)
        self.assertEqual(q.net_effective,Decimal('23.13'))
        self.assertEqual(provider_table(q)[1]['Net unassigned cost'],'USD 2.00')
    def test_empty_scope_is_missing_not_zero_coverage(self):
        self.con.execute('DELETE FROM billing')
        q=analyze_quality(self.ctx,self.query)
        self.assertEqual(q.missing_days,5)
        self.assertEqual(q.missing_provider_days,15)
        self.assertEqual(q.charge_rows,0)
        self.assertEqual(len(gap_table(q)),4)
        self.assertIn('not zero cost',QUALITY_NOTE)
    def test_intervals_are_inclusive_and_compact(self):
        start,end=date(2024,2,27),date(2024,3,2)
        self.assertEqual(missing_intervals([date(2024,2,29),date(2024,2,29),date(2024,3,2)],start,end),
                         ((start,date(2024,2,28)),(date(2024,3,1),date(2024,3,1))))
        self.assertEqual(missing_intervals([],date.min,date.max),((date.min,date.max),))
    def test_whitespace_owner(self):
        self.con.execute("INSERT INTO billing VALUES ('2025-01-01','AWS','USD',?,10.00)",['\tunknown\n'])
        self.assertEqual(analyze_quality(self.ctx,self.query).unassigned_rows,4)

if __name__=='__main__':unittest.main()
