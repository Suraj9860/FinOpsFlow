"""Non-destructive billing quality audit and exploratory analysis."""
from pathlib import Path
import argparse
import json
from decimal import Decimal
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
COLS = 'ChargePeriodStart ProviderName ServiceName RegionName ResourceId BillingCurrency BilledCost EffectiveCost ChargeCategory BusinessUnit'.split()
COSTS = ['BilledCost', 'EffectiveCost']

def run(source, out):
    out.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(source, dtype=str, keep_default_na=False)
    missing = set(COLS) - set(raw.columns)
    if missing:
        raise ValueError(f'Missing columns: {sorted(missing)}')
    df = raw.copy()
    blank = df[COLS].apply(lambda s: s.str.strip().eq(''))
    dates = pd.to_datetime(df.ChargePeriodStart, format='%d-%m-%Y', errors='coerce')
    invalid = blank.any(axis=1) | dates.isna()
    quality = {'rows': len(df), 'columns': len(df.columns), 'blank_cells': int(blank.sum().sum()), 'exact_duplicate_rows': int(raw.duplicated().sum()), 'invalid_dates': int(dates.isna().sum())}
    for col in COSTS:
        valid = df[col].str.fullmatch(r'[+-]?\d+(\.\d{1,2})?')
        quality['invalid_'+col] = int((~valid).sum())
        invalid |= ~valid
    quality['rows_requiring_review'] = int(invalid.sum())
    quality['source'] = str(source)
    quality['data_type'] = 'synthetic development billing'
    (out/'quality_report.json').write_text(json.dumps(quality, indent=2))
    if invalid.any() or raw.duplicated().any():
        df[invalid | raw.duplicated(keep=False)].to_csv(out/'review_rows.csv', index=False)
        raise ValueError('Review flagged rows before publishing financial totals; no records changed.')
    for col in COSTS:
        df[col] = df[col].map(lambda v: int(Decimal(v)*100))
    df['Month'] = dates.dt.strftime('%Y-%m')
    for name, keys in [('provider_cost',['BillingCurrency','ProviderName']),('service_cost',['BillingCurrency','ServiceName']),('monthly_cost',['BillingCurrency','Month']),('department_cost',['BillingCurrency','BusinessUnit']),('region_cost',['BillingCurrency','RegionName']),('daily_cost',['BillingCurrency','ChargePeriodStart'])]:
        result = df.groupby(keys, dropna=False)[COSTS].sum().reset_index()
        for col in COSTS:
            result[col] = result[col].map(lambda v: f'{Decimal(int(v))/100:.2f}')
        result.to_csv(out/f'{name}.csv', index=False)
    totals = df.groupby('BillingCurrency')[COSTS].sum()
    reconciliation = {currency:{col:{'before':f'{Decimal(int(row[col]))/100:.2f}','after':f'{Decimal(int(row[col]))/100:.2f}'} for col in COSTS} for currency,row in totals.iterrows()}
    (out/'reconciliation.json').write_text(json.dumps(reconciliation, indent=2))
    print(json.dumps(quality, indent=2)); print('Audit passed. Original data unchanged. Reports:',out)

if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--input',type=Path,default=ROOT/'data/FinOpsFlow_Billing.csv'); p.add_argument('--output',type=Path,default=ROOT/'reports/billing_audit'); a=p.parse_args(); run(a.input,a.output)
