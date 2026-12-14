import pandas as pd
import plotly.express as px
import streamlit as st
from common.sql_analytics import filters, query, aggregate
from common.optimization import scenario, growth

st.title('Cost Optimization')
st.caption('Synthetic development billing | Investigation priorities, not verified savings')
ctx = filters()
where, params, rev, currency = ctx
money = lambda x: f'{currency} {x:,.2f}'
summary = query(f"SELECT sum(EffectiveCost) AS net, sum(CASE WHEN EffectiveCost>0 THEN EffectiveCost ELSE 0 END) AS positive, sum(CASE WHEN ChargeCategory='Credit' THEN EffectiveCost ELSE 0 END) AS credits FROM billing {where}", params, rev).iloc[0]
if pd.isna(summary.net):
    st.info('No billing records match these filters.'); st.stop()
services = query(f'SELECT ProviderName AS provider, ServiceName AS service, sum(EffectiveCost) AS cost FROM billing {where} GROUP BY 1,2 ORDER BY cost DESC', params, rev)
resources = query(f'SELECT ProviderName AS provider, ServiceName AS service, ResourceId AS resource, sum(EffectiveCost) AS cost FROM billing {where} GROUP BY 1,2,3 ORDER BY cost DESC', params, rev)
a,b,c = st.columns(3)
a.metric('Net effective cost', money(summary.net)); b.metric('Positive charge cost', money(summary.positive)); c.metric('Net credit category cost', money(summary.credits))
st.subheader('Optimization investigation priorities')
positive = services[services.cost>0].copy()
if not positive.empty:
    positive['share_pct'] = positive.cost / positive.cost.sum()*100
    positive['priority'] = range(1,len(positive)+1)
    positive['action'] = 'Review utilization, demand and pricing before changing capacity'
    positive['label'] = positive.provider + ' / ' + positive.service
    st.plotly_chart(px.bar(positive.head(10).sort_values('cost'), x='cost', y='label', color='provider', orientation='h', labels={'cost':f'Effective cost ({currency})','label':'Service'}, color_discrete_map={'AWS':'#FF9900','Azure':'#38BDF8','GCP':'#34D399'}), use_container_width=True)
    top=positive.iloc[0]
    st.write(f"Highest priority by positive net service cost: **{top.label}** ({money(top.cost)}; {top.share_pct:.1f}% of positive net service costs).")
    st.dataframe(positive.drop(columns='label'), use_container_width=True)
    st.download_button('Export investigation priorities', positive.drop(columns='label').to_csv(index=False), 'optimization_priorities.csv','text/csv')
st.subheader('Provider comparison')
st.dataframe(aggregate('ProviderName',ctx),use_container_width=True)
st.subheader('Highest-cost resources')
st.dataframe(resources.head(20),use_container_width=True)
st.download_button('Export resource costs',resources.to_csv(index=False),'optimization_resources.csv','text/csv')
st.subheader('Service growth drivers')
monthly=query(f"SELECT date_trunc('month',ChargePeriodStart) AS month, ProviderName AS provider, ServiceName AS service, sum(EffectiveCost) AS cost FROM billing {where} GROUP BY 1,2,3 ORDER BY 1",params,rev)
start,end=map(pd.Timestamp,params[1:3]); months=pd.period_range(start,end,freq='M'); complete=[m for m in months if m.start_time>=start and m.end_time.normalize()<=end]
if len(complete)>=2:
    prev,cur=complete[-2:]; monthly['period']=pd.to_datetime(monthly.month).dt.to_period('M')
    p=monthly[monthly.period==prev].set_index(['provider','service']).cost
    q=monthly[monthly.period==cur].set_index(['provider','service']).cost
    if not p.empty and not q.empty:
        comparison=pd.concat([p.rename('previous'),q.rename('current')],axis=1).fillna(0).reset_index(); comparison['change']=comparison.current-comparison.previous; comparison['growth_pct']=[growth(c,p) for c,p in zip(comparison.current,comparison.previous)]
        st.caption(f'{cur} versus {prev}; absent service groups treated as zero within observed months.')
        st.dataframe(comparison.sort_values('change',ascending=False),use_container_width=True)
    else: st.info('Both months require billing observations.')
else: st.info('Select at least two complete calendar months.')
st.subheader('Savings scenario calculator')
if not positive.empty:
    choice=st.selectbox('Service to investigate',positive.label.tolist()); base=positive.loc[positive.label==choice,'cost'].iloc[0]; pct=st.slider('Hypothetical cost reduction (%)',0,50,10)
    st.metric('Illustrative reduction for selected period',money(scenario(base,pct)))
    st.caption('Scenario only. Assumes a proportional reduction in positive net service cost; not a forecast or verified savings. Utilization and contractual pricing are not available.')
