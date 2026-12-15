from pathlib import Path
import ast
import shutil
import tempfile

TARGETS = ['dashboards/01_Executive_Overview/dashboard.py', 'dashboards/02_Cloud_Cost_Analysis/dashboard.py', 'dashboards/06_Cost_Optimization/dashboard.py']

def migrate(source):
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines: offsets.append(offsets[-1]+len(line.encode('utf-8')))
    raw = source.encode('utf-8')
    edits = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute): continue
        if not isinstance(node.func.value, ast.Name) or node.func.value.id != 'st': continue
        if node.func.attr not in ('dataframe','plotly_chart'): continue
        for kw in node.keywords:
            if kw.arg != 'use_container_width': continue
            if any(k.arg == 'width' for k in node.keywords): raise ValueError('Conflicting width arguments')
            if not isinstance(kw.value, ast.Constant) or type(kw.value.value) is not bool: raise ValueError('Review dynamic width manually')
            edits.append((offsets[kw.lineno-1]+kw.col_offset, offsets[kw.end_lineno-1]+kw.end_col_offset, b'width="stretch"' if kw.value.value else b'width="content"'))
    for a,b,c in sorted(edits,reverse=True): raw=raw[:a]+c+raw[b:]
    return raw.decode('utf-8'),len(edits)

TESTS = '''import unittest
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
'''

def install(root):
    app=root/'app.py'
    old=app.read_text(encoding='utf-8')
    if 'FinOpsFlow v0.3.8' not in old: raise SystemExit('Expected v0.3.8; no changes made.')
    if 'premium_theme' not in old: raise SystemExit('Theme not detected; no changes made.')
    files={'app.py':old.replace('FinOpsFlow v0.3.8','FinOpsFlow v0.3.9'), 'tests/test_stability.py':TESTS, 'UPDATE_v0.3.9.md':'# v0.3.9\nMigrated deprecated Streamlit width arguments in the three assigned dashboards. Added nine regression tests for optimization calculations and recommendations. Existing theme, data and warehouse preserved. Browser connectivity requires separate runtime verification.\n'}
    total=0
    for name in TARGETS:
        source=(root/name).read_text(encoding='utf-8'); new,n=migrate(source); total+=n
        if n: files[name]=new
    for name,content in files.items():
        if name.endswith('.py'): compile(content,name,'exec')
    backup=Path(tempfile.mkdtemp(prefix='FinOpsFlow_039_backup_'))
    for name in files:
        p=root/name
        if p.exists():
            b=backup/name; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,b)
    written=[]
    try:
        for name,content in files.items():
            p=root/name; p.parent.mkdir(parents=True,exist_ok=True); written.append(name); p.write_text(content,encoding='utf-8'); print('Updated:',name)
    except Exception:
        for name in written:
            p=root/name; b=backup/name
            if b.exists(): shutil.copy2(b,p)
            elif p.exists(): p.unlink()
        raise
    print('Width arguments migrated:',total,'\nBackup:',backup)

if __name__=='__main__': install(Path.cwd())
