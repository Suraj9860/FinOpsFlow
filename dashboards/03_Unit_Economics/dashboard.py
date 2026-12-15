import streamlit as st
import pandas as pd
import plotly.express as px
from common.sql_analytics import filters, query
from common.remaining_metrics import telemetry, allocate, anomalies
where, params, rev, currency = filters()
def q(select, suffix=''):
    return query('SELECT '+select+' FROM billing '+where+' '+suffix,params,rev)
st.title('Unit Economics')
st.warning('Synthetic operational telemetry: illustrative only. User-days are not unique customers. All selected cloud costs are allocated by premium user share; this is an assumption.')
d=q('ChargePeriodStart AS day, sum(EffectiveCost) AS cost','GROUP BY 1 ORDER BY 1')
if d.empty: st.info('No billing records'); st.stop()
d['day']=pd.to_datetime(d.day)
t=telemetry(pd.DatetimeIndex(d.day)); d=d.merge(t,on='day',validate='one_to_one')
d['premium_cost']=d.cost*d.premium/d.active
d['cost_per_active_user_day']=d.cost/d.active
d['cost_per_premium_user_day']=d.premium_cost/d.premium
d['cost_per_api_call']=d.cost/d.api_calls
c=st.columns(3)
c[0].metric('Cost / active user-day',f'{currency} {d.cost.sum()/d.active.sum():.4f}')
c[1].metric('Allocated cost / premium user-day',f'{currency} {d.premium_cost.sum()/d.premium.sum():.4f}')
c[2].metric('Cost / API call',f'{currency} {d.cost.sum()/d.api_calls.sum():.5f}')
st.plotly_chart(px.line(d,x='day',y=['cost_per_active_user_day','cost_per_premium_user_day']),width='stretch')
st.caption('Premium revenue is simulated at 2.50 USD per premium user-day. Cloud contribution is not full profitability; provider filters select only part of infrastructure costs.')
if currency=='USD': st.metric('Illustrative premium cloud contribution',f'USD {d.revenue.sum()-d.premium_cost.sum():,.2f}')
st.dataframe(d,width='stretch'); st.download_button('Export unit economics',d.to_csv(index=False),'unit_economics.csv','text/csv')
