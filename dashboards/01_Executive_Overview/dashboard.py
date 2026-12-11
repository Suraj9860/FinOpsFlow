import streamlit as st
import plotly.express as px
from common.sql_analytics import filters, query, aggregate

st.title('Executive Overview')
st.caption('Synthetic development billing | DuckDB analytics')
ctx = filters()
where, params, rev, currency = ctx
k = query('SELECT count(*) AS records, sum(BilledCost) AS billed, sum(EffectiveCost) AS effective FROM billing'+where, params, rev).iloc[0]
if not k.records: st.warning('No matching records'); st.stop()
cols = st.columns(4)
cols[0].metric('Billed cost', f'{currency} {k.billed:,.2f}')
cols[1].metric('Effective cost', f'{currency} {k.effective:,.2f}')
cols[2].metric('Average per calendar day', f'{currency} {k.effective/((params[2]-params[1]).days+1):,.2f}')
cols[3].metric('Billing records', f'{int(k.records):,}')
monthly = aggregate("date_trunc('month', ChargePeriodStart)",ctx).sort_values('category')
st.plotly_chart(px.line(monthly,x='category',y=['billed','effective'],markers=True,title='Monthly cost trend (selected period)'),use_container_width=True)
providers = aggregate('ProviderName',ctx)
st.plotly_chart(px.bar(providers,x='category',y='effective',color='category',title='Effective cost by provider'),use_container_width=True)
lead=providers.iloc[0]
st.info(f'Highest net effective cost provider: {lead.category} ({currency} {lead.effective:,.2f}). Review its service breakdown before making optimization decisions.')
st.caption('Billed minus effective cost is not necessarily realized savings. Partial months are not directly comparable.')
st.download_button('Export monthly summary',monthly.to_csv(index=False),'monthly_summary.csv','text/csv')
