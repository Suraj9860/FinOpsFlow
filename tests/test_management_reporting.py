import unittest
from datetime import date
from dataclasses import replace
from common.business_insights import PAGES, finding, make_report
from common.management_reporting import (ReportScope, kpi_snapshot, report_table, make_snapshot,
    matching_snapshots, html_report, invalidate_page, SNAPSHOT_KEY)
from common.smart_comparison import Indicator

class ManagementReportTests(unittest.TestCase):
    def setUp(self):
        self.params=('USD',date(2025,12,1),date(2025,12,31),'AWS','Azure')
        self.revision='import:one'
        self.source='User-imported billing (unverified source)'
        self.scope=ReportScope.from_params(self.params,self.revision,self.source)
        self.assumptions={'Method':'Test model','Weights':{'Engineering':1}}
        self.findings=[finding('Spend','Observed cost','Review source','Supports review')]
        self.kpis=kpi_snapshot([('Net cloud spend','USD 12.34','Signed cost')],[Indicator('↑ 2.0%','up-cost','Prior scope')])

    def snapshot(self,page,params=None,revision=None,full_scope=True,source=None,findings=None):
        params=params or self.params;revision=revision or self.revision;source=source or self.source
        rows=make_report(page,params,revision,'Effective cost',self.assumptions,findings or self.findings,
                         '2026-12-31T00:00:00+00:00',provenance=source)
        return make_snapshot(page,params,revision,source,'Effective cost',self.assumptions,rows,self.kpis,
                             (report_table('Billing details',[{'Provider':'AWS','Net effective cost':'USD 12.34'}]),),
                             full_scope,'Resource-specific scope' if not full_scope else '')

    def test_exact_scope_and_provider_order(self):
        p=self.params[:3]+('Azure','AWS')
        s=self.snapshot(PAGES[1],p)
        self.assertEqual(s.scope,self.scope)
        self.assertEqual(matching_snapshots({PAGES[1]:s},self.scope)[0],(s,))

    def test_exact_provider_identity_not_comma_joined(self):
        a=ReportScope.from_params(self.params[:3]+('A, B',),self.revision,self.source)
        b=ReportScope.from_params(self.params[:3]+('A','B'),self.revision,self.source)
        self.assertNotEqual(a,b)

    def test_exclude_other_revision_dates_currency_providers_or_source(self):
        s=self.snapshot(PAGES[0])
        variations=[replace(s.scope,revision='import:two'),replace(s.scope,start='2025-12-02'),
                    replace(s.scope,end='2025-12-30'),replace(s.scope,currency='EUR'),
                    replace(s.scope,providers=('AWS',)),replace(s.scope,source='Synthetic development billing')]
        for v in variations:
            with self.subTest(v=v):
                self.assertFalse(matching_snapshots({PAGES[0]:s},v)[0])
        self.assertIn('Different billing scope',matching_snapshots({PAGES[0]:s},variations[0])[1][PAGES[0]])

    def test_narrowed_report_is_individual_not_consolidated(self):
        s=self.snapshot(PAGES[1],full_scope=False)
        matches,status=matching_snapshots({PAGES[1]:s},self.scope)
        self.assertFalse(matches)
        self.assertIn('Narrowed analysis',status[PAGES[1]])
        self.assertIn('Narrowed page analysis',html_report((s,),self.scope).decode())
        with self.assertRaises(ValueError):html_report((s,),self.scope,True)

    def test_complete_report_uses_six_sections_and_no_overlapping_total(self):
        snap={p:self.snapshot(p) for p in reversed(PAGES)}
        matches,status=matching_snapshots(snap,self.scope)
        self.assertTrue(all(v=='Ready' for v in status.values()))
        html=html_report(matches,self.scope,True,status).decode()
        self.assertIn('Complete report · 6/6',html)
        self.assertEqual(html.count('<section class="dashboard">'),6)
        self.assertIn('Do not add costs across dashboards',html)
        self.assertIn('USD 12.34',html);self.assertIn('Prior scope',html)
        self.assertIn('Effective cost',html);self.assertIn('Snapshot generated (UTC)',html)
        self.assertNotIn('https://',html)
        self.assertIn('@media print',html)

    def test_partial_report_names_excluded_pages(self):
        s=self.snapshot(PAGES[0])
        matches,status=matching_snapshots({PAGES[0]:s},self.scope)
        html=html_report(matches,self.scope,True,status).decode()
        self.assertIn('Partial report · 1/6',html)
        self.assertIn('Unit Economics: Not generated',html)
        self.assertEqual(html.count('<section class="dashboard">'),1)

    def test_html_escapes_untrusted_text(self):
        attack='<img src=x onerror="alert(1)"><script>alert(1)</script>'
        s=self.snapshot(PAGES[0],findings=[finding(attack,attack,attack,attack)])
        html=html_report((s,),self.scope).decode()
        self.assertNotIn('<script>',html)
        self.assertNotIn('<img src=x',html)
        self.assertIn('&lt;script&gt;',html)
        self.assertIn('Content-Security-Policy',html)

    def test_fails_on_mixed_snapshots_and_duplicate_pages(self):
        s=self.snapshot(PAGES[0]); other=self.snapshot(PAGES[1],revision='another')
        for entries in ((s,other),(s,s)):
            with self.assertRaises(ValueError):html_report(entries,self.scope,True)

    def test_reject_mismatched_rows(self):
        s=self.snapshot(PAGES[0]);rows=[dict(s.rows[0],currency='EUR')]
        with self.assertRaises(ValueError):
            make_snapshot(PAGES[0],self.params,self.revision,self.source,'Effective cost',{},rows)

    def test_page_invalidation_preserves_other_pages(self):
        state={SNAPSHOT_KEY:{p:self.snapshot(p) for p in PAGES}}
        invalidate_page(state,PAGES[0])
        self.assertEqual(len(state[SNAPSHOT_KEY]),5)
        self.assertNotIn(PAGES[0],state[SNAPSHOT_KEY])

    def test_report_table_clipping_is_explicit(self):
        tbl=report_table('Rows',[{'Cost':i} for i in range(11)],limit=5)
        self.assertEqual(len(tbl.rows),5)
        self.assertIn('5 of 11',tbl.note)

if __name__=='__main__':unittest.main()
