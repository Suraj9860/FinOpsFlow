import streamlit as st
import pandas as pd
import plotly.express as px
from common.sql_analytics import filters, query
from common.remaining_metrics import telemetry, allocate, anomalies
where, params, rev, currency = filters()
def q(select, suffix=''):
    return query('SELECT '+select+' FROM billing '+where+' '+suffix,params,rev)
st.title('Anomaly Detection')
st.caption('Daily cost spikes against the preceding 14 observed billing days. Statistical flags are investigation leads, not confirmed incidents.')
threshold=st.slider('Standard deviation threshold',2.0,5.0,3.0,0.5)
d=q('ChargePeriodStart AS day, sum(EffectiveCost) AS cost','GROUP BY 1 ORDER BY 1')
if d.empty: st.info('No billing records'); st.stop()
a=anomalies(d,threshold); flagged=a[a.flag].copy(); flagged['excess']=flagged.cost-flagged.baseline
flagged['severity']=flagged.score.map(lambda x:'High' if pd.isna(x) or x>=4 else 'Review')
st.metric('Flagged billing days',len(flagged)); st.metric('Cost above baseline on flagged days',f'{currency} {flagged.excess.sum():,.2f}')
fig=px.line(a,x='day',y=['cost','baseline']); fig.add_scatter(x=flagged.day,y=flagged.cost,mode='markers',name='Flagged',marker=dict(color='#ff6666',size=10)); st.plotly_chart(fig,width='stretch')
st.dataframe(flagged,width='stretch'); st.download_button('Export anomaly review',flagged.to_csv(index=False),'anomalies.csv','text/csv')
st.info('Webhook alerts and resource-level anomaly models are not enabled in this prototype.')
