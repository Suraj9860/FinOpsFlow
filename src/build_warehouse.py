from pathlib import Path
import csv
from datetime import datetime
from decimal import Decimal
import json
import time
import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/FinOpsFlow_Billing.csv'
PARQUET = ROOT / 'data/processed/FinOpsFlow_Billing.parquet'
DATABASE = ROOT / 'database/finopsflow.duckdb'
REPORT = ROOT / 'reports/benchmarks/warehouse_validation.json'
COLS = ['ChargePeriodStart','ProviderName','ServiceName','RegionName','ResourceId','BillingCurrency','BilledCost','EffectiveCost','ChargeCategory','BusinessUnit']
SCHEMA = pa.schema([(c, pa.date32() if c == COLS[0] else pa.decimal128(20,2) if c in COLS[6:8] else pa.string()) for c in COLS])

def build():
    for p in (PARQUET,DATABASE,REPORT):
        p.parent.mkdir(parents=True, exist_ok=True)
    temp = PARQUET.with_suffix('.tmp.parquet')
    totals = {}
    count = 0
    start = time.perf_counter()
    with SOURCE.open(encoding='utf-8-sig', newline='') as f, pq.ParquetWriter(temp, SCHEMA, compression='zstd') as writer:
        reader = csv.DictReader(f)
        if not set(COLS).issubset(reader.fieldnames or []):
            raise ValueError('Required columns missing')
        batch = []
        for row in reader:
            r = {c: row[c] for c in COLS}
            if any(v is None or not v.strip() for v in r.values()):
                raise ValueError(f'Blank field at row {reader.line_num}')
            d = r[COLS[0]]
            r[COLS[0]] = datetime.strptime(d, '%Y-%m-%d' if len(d.split('-')[0]) == 4 else '%d-%m-%Y').date()
            for c in COLS[6:8]:
                v = Decimal(r[c]); q = v.quantize(Decimal('0.01'))
                if not v.is_finite() or v != q: raise ValueError(f'Invalid cost at row {reader.line_num}')
                r[c] = q
            t = totals.setdefault(r['BillingCurrency'], [0,Decimal(0),Decimal(0)])
            t[0]+=1; t[1]+=r['BilledCost']; t[2]+=r['EffectiveCost']; count+=1
            batch.append(r)
            if len(batch)>=50000:
                writer.write_table(pa.Table.from_pylist(batch,schema=SCHEMA)); batch.clear()
        if batch: writer.write_table(pa.Table.from_pylist(batch,schema=SCHEMA))
    if not count: raise ValueError('Empty dataset')
    with duckdb.connect(str(DATABASE)) as con:
        con.execute('BEGIN TRANSACTION')
        try:
            con.execute('CREATE OR REPLACE TABLE billing AS SELECT * FROM read_parquet(?)',[str(temp)])
            actual = {r[0]:list(r[1:]) for r in con.execute('SELECT BillingCurrency, count(*), sum(BilledCost), sum(EffectiveCost) FROM billing GROUP BY 1').fetchall()}
            if actual != totals: raise ValueError('Financial reconciliation failed')
            con.execute('CREATE OR REPLACE VIEW monthly_cost AS SELECT date_trunc(\'month\', ChargePeriodStart) AS month, BillingCurrency, ProviderName, sum(BilledCost) AS BilledCost, sum(EffectiveCost) AS EffectiveCost FROM billing GROUP BY 1,2,3')
            con.execute('COMMIT')
        except Exception:
            con.execute('ROLLBACK'); raise
        t0=time.perf_counter(); con.execute('SELECT * FROM monthly_cost').fetchall(); elapsed=time.perf_counter()-t0
    temp.replace(PARQUET)
    report={'rows':count,'totals_by_currency':{k:[v[0],str(v[1]),str(v[2])] for k,v in totals.items()},'reconciliation':'passed','csv_bytes':SOURCE.stat().st_size,'parquet_bytes':PARQUET.stat().st_size,'build_seconds':round(time.perf_counter()-start,3),'monthly_query_seconds':round(elapsed,6)}
    REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))

if __name__ == '__main__': build()
