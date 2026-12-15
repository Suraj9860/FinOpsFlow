import streamlit as st
import pandas as pd
import plotly.express as px
from common.sql_analytics import filters, query
from common.remaining_metrics import telemetry, allocate, anomalies
where, params, rev, currency = filters()
def q(select, suffix=''):
    return query('SELECT '+select+' FROM billing '+where+' '+suffix,params,rev)
import plotly.graph_objects as go
st.title('Cost Allocation')
st.caption('Synthetic billing; shared services distributed using explicit user-defined weights.')
d=q('BusinessUnit AS unit, sum(EffectiveCost) AS cost','GROUP BY 1 ORDER BY 2 DESC')
if d.empty: st.info('No billing records'); st.stop()
costs=dict(zip(d.unit,d.cost)); units=[k for k in costs if k!='Shared Services']
if not units: st.warning('No recipient business units in selection'); st.stop()
weights={k:st.number_input('Allocation weight: '+k,min_value=0.0,value=1.0,key='alloc_'+k) for k in units}
if sum(weights.values())==0: st.warning('Enter a positive weight'); st.stop()
a=allocate(costs,weights)
out=pd.DataFrame({'unit':list(a),'allocated_cost':list(a.values())}); out['direct_cost']=out.unit.map(costs).fillna(0); out['shared_allocated']=out.allocated_cost-out.direct_cost
st.metric('Total allocated cost',f'{currency} {out.allocated_cost.sum():,.2f}'); st.metric('Reconciliation variance',f'{currency} {out.allocated_cost.sum()-d.cost.sum():,.2f}')
st.plotly_chart(px.bar(out,x='unit',y=['direct_cost','shared_allocated'],barmode='relative'),width='stretch')
if costs.get('Shared Services',0)>0:
    st.plotly_chart(go.Figure(go.Sankey(node=dict(label=['Shared Services']+units),link=dict(source=[0]*len(units),target=list(range(1,len(units)+1)),value=[costs['Shared Services']*weights[k]/sum(weights.values()) for k in units]))),width='stretch')
else: st.caption('Sankey omitted for nonpositive shared cost; signed amounts remain in table.')
st.dataframe(out,width='stretch'); st.download_button('Export allocation',out.to_csv(index=False),'allocation.csv','text/csv')
