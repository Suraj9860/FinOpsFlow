from pathlib import Path
import duckdb
import streamlit as st

DB = Path(__file__).resolve().parents[1] / 'database/finopsflow.duckdb'

@st.cache_data(ttl=300)
def query(sql, params=(), revision=0):
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.execute(sql, list(params)).df()

def filters():
    if not DB.exists():
        st.error('Run python src/build_warehouse.py first.')
        st.stop()
    rev = DB.stat().st_mtime_ns
    bounds = query('SELECT min(ChargePeriodStart) AS lo, max(ChargePeriodStart) AS hi FROM billing', revision=rev).iloc[0]
    currencies = query('SELECT DISTINCT BillingCurrency FROM billing ORDER BY 1', revision=rev).iloc[:,0].tolist()
    currency = st.sidebar.selectbox('Currency', currencies)
    providers = query('SELECT DISTINCT ProviderName FROM billing WHERE BillingCurrency=? ORDER BY 1', (currency,), rev).iloc[:,0].tolist()
    chosen = st.sidebar.multiselect('Providers', providers, default=providers)
    dates = st.sidebar.date_input('Billing period', (bounds.lo.date(), bounds.hi.date()), min_value=bounds.lo.date(), max_value=bounds.hi.date())
    if len(dates)!=2 or not chosen:
        st.warning('Select providers and a complete date range.'); st.stop()
    where = ' WHERE BillingCurrency=? AND ChargePeriodStart BETWEEN ? AND ? AND ProviderName IN (' + ','.join('?' for _ in chosen) + ')'
    return where, (currency,*dates,*chosen), rev, currency

def aggregate(dimension, context, limit=None):
    allowed = {'ProviderName','ServiceName','RegionName','BusinessUnit','ResourceId','ChargeCategory',"date_trunc('month', ChargePeriodStart)",'ChargePeriodStart'}
    if dimension not in allowed: raise ValueError('Unsupported dimension')
    where, params, rev, _ = context
    sql = f'SELECT {dimension} AS category, sum(BilledCost) AS billed, sum(EffectiveCost) AS effective, count(*) AS records FROM billing {where} GROUP BY 1 ORDER BY effective DESC'
    if limit is not None: sql += f' LIMIT {int(limit)}'
    return query(sql, params, rev)
