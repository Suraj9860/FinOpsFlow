from common.export_safety import safe_csv
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from common.presentation import COLORS
from common.sql_analytics import filters, aggregate, query
from common.presentation import chart, money, compact
from common.drilldown import narrow, concentration
from common.dashboard_overview import DashboardOverview, trend_chart, distribution_chart
from common.business_insights import cloud_insights, render_insights
from common.smart_comparison import prior_period
from common.data_quality import analyze_quality, render_quality, QUALITY_NOTE, money as quality_money
from common.management_reporting import report_table

cover=DashboardOverview()

from common.sql_analytics import provenance
with st.expander('Billing Data Hub · Import CSV or Parquet'):
    from common.billing_import import render_import
    render_import()
ctx=filters(); where,params,rev,currency=ctx
insight_params = tuple(params)
quality=analyze_quality(ctx,query)
quality_providers,quality_gaps=render_quality(quality,st.container())
with st.expander('Resource drill-down & cost measure',expanded=False):
    st.subheader('Resource drill-down')
    st.caption('Filters apply to resource analysis charts and exports; the data quality panel describes the global billing scope before drill-down. Empty selection means all available values.')
    dimensions=[('ServiceName','Services'), ('RegionName','Regions'), ('BusinessUnit','Business units'), ('ResourceId','Resources')]
    def reset_drill():
        for dimension,_ in dimensions:
            st.session_state.pop('drill_'+dimension,None)
    st.button('Reset drill-down filters',on_click=reset_drill)
    columns=st.columns(2)
    for i,(dimension,label) in enumerate(dimensions):
        where,params,rev,currency=ctx
        options=query(f'SELECT DISTINCT {dimension} FROM billing'+where+' ORDER BY 1',params,rev).iloc[:,0].tolist()
        key='drill_'+dimension
        if key in st.session_state:
            st.session_state[key]=[x for x in st.session_state[key] if x in options]
        selected=columns[i%2].multiselect(label,options,key=key,placeholder='All '+label.lower())
        ctx=narrow(ctx,dimension,selected)
    where,params,rev,currency=ctx
    measure=st.radio('Cost measure',['effective','billed'],horizontal=True)
resource_sql='SELECT ProviderName AS provider, ServiceName AS service, ResourceId AS resource, sum(BilledCost) AS billed, sum(EffectiveCost) AS effective, count(*) AS records FROM billing'+where+' GROUP BY 1,2,3'
resources=query(resource_sql,params,rev)
if resources.empty:
    st.warning('No matching billing records. Adjust your filters.')
    st.stop()
resources=resources.sort_values(measure,ascending=False)
share=concentration(resources[measure])
prior=prior_period(ctx,query,providers=insight_params[3:])
previous=query(resource_sql,prior.params,rev) if prior.covered else None
cover.cards([
    ('Net Selected Cost',compact(resources[measure].sum(),currency),f'Net {measure} cost · includes credits'),
    ('Billing Records',f'{int(resources.records.sum()):,}','Charge rows in current drill-down'),
    ('Resource Cost Groups',f'{len(resources):,}','Provider / service / resource groups'),
    ('Top 5 Cost Share',f'{share:.1f}%' if share is not None else 'N/A','Share of positive net resource-group cost'),
], comparisons=[
    prior.indicator(resources[measure].sum(),previous[measure].sum() if previous is not None else None,True),
    prior.indicator(resources.records.sum(),previous.records.sum() if previous is not None else None),
    prior.indicator(len(resources),len(previous) if previous is not None else None),
    None,
])
daily_trend=(params[2]-params[1]).days+1<=62
trend_dimension='ChargePeriodStart' if daily_trend else "date_trunc('month', ChargePeriodStart)"
monthly=aggregate(trend_dimension,ctx).sort_values('category')
if daily_trend:
    monthly=(monthly.set_index('category').reindex(pd.date_range(params[1],params[2],freq='D'))
             .rename_axis('category').reset_index())
providers=aggregate('ProviderName',ctx).sort_values(measure,ascending=False)
cover.charts(
    trend_chart(monthly.category,monthly[measure],currency,'Cloud Cost Trend'+(' · daily' if daily_trend else ''),daily=daily_trend),
    distribution_chart(providers.category,providers[measure],currency,'Spend by Cloud Provider'),
    'Current drill-down scope and cost measure; credits remain included.'+(' Missing billing dates are not zero.' if daily_trend else ' Month buckets may be partial.'))
findings=cloud_insights(resources,measure,currency)
cover.insights(findings)
st.divider()
st.header('Detailed resource analysis')
st.caption('Concentration denominator is the sum of positive net resource-group costs; negative groups are excluded only from this percentage.')
if share is not None:
    lead=resources.iloc[0]
    st.write(f'Investigate {lead.provider} / {lead.service} / {lead.resource}: {money(lead[measure],currency)}. Compare usage and pricing before proposing savings.')
st.dataframe(resources.head(20),hide_index=True,width="stretch")
st.download_button('Export filtered resource summary',safe_csv(resources),'filtered_resource_cost.csv','text/csv')
limit=st.selectbox('Number of categories',[10,20,50])
for tab,dimension in zip(st.tabs(['Services','Regions','Departments','Resources','Charge categories']),['ServiceName','RegionName','BusinessUnit','ResourceId','ChargeCategory']):
    with tab:
        data=aggregate(dimension,ctx).sort_values(measure,ascending=False)
        if data.empty: st.warning('No matching records'); continue
        top=data.head(limit)
        chart(px.bar(top,x=measure,y='category',orientation='h',color=measure,color_continuous_scale='Blues',title=f'Top {len(top)} by {measure} cost',labels={'category':dimension,measure:f'Cost ({currency})'}).update_yaxes(autorange='reversed'),max(340,min(950,len(top)*24+100)))
        st.write(f'Highest net cost: **{top.iloc[0].category}** — {money(top.iloc[0][measure],currency)}.')
        st.dataframe(data,hide_index=True,width="stretch")
        st.download_button('Export summary',safe_csv(data),f'{dimension}_cost.csv','text/csv',key=dimension)
st.subheader('Cost allocation flow')
col={'effective':'EffectiveCost','billed':'BilledCost'}[measure]
flow=query(f'SELECT ProviderName AS provider, BusinessUnit AS unit, sum({col}) AS cost FROM billing'+where+' GROUP BY 1,2',params,rev)
positive=flow[flow.cost>0]
if not positive.empty:
    p=list(positive.provider.unique()); u=list(positive.unit.unique())
    chart(go.Figure(go.Sankey(node=dict(label=p+u,pad=18,color=[COLORS.get(x,"#64748B") for x in p]+["#64748B"]*len(u)),link=dict(source=[p.index(x) for x in positive.provider],target=[len(p)+u.index(x) for x in positive.unit],value=positive.cost.tolist(),color=[COLORS.get(x,"#64748B") for x in positive.provider],hovertemplate="%{source.label} to %{target.label}: %{value:,.2f} "+currency+"<extra></extra>"))).update_layout(title=f'Provider to business unit ({currency})'),420)
    st.caption('Positive net provider-to-unit flows only; zero and negative net flows are excluded from Sankey. This is not customer-level allocation.')
st.subheader('Billed / effective cost bridge')
k=query('SELECT sum(BilledCost) AS billed,sum(EffectiveCost) AS effective FROM billing'+where,params,rev).iloc[0]
if k.billed is not None and __import__('pandas').notna(k.billed):
    chart(go.Figure(go.Waterfall(x=['Billed cost','Accounting difference','Effective cost'],measure=['absolute','relative','total'],y=[k.billed,k.effective-k.billed,0],text=[money(k.billed,currency),money(k.effective-k.billed,currency),money(k.effective,currency)],textposition="outside")).update_layout(yaxis_title=f'Cost ({currency})',yaxis=dict(autorange=True)).update_traces(cliponaxis=False),350)
    st.caption('Accounting bridge only; the difference is not necessarily realized savings.')

# FinOpsFlow v0.4.8: business insights and reporting
insight_drills = {label: list(st.session_state.get("drill_"+dimension, [])) or "All"
                  for dimension,label in dimensions}
render_insights("Cloud Cost Analysis", insight_params, rev, measure.title()+" cost",
    {"Drill-down filters": insight_drills, "Analysis": "Provider/service/resource groups",
     "Data quality scope":"Global billing filters before resource drill-down",
     "Observed billing days":f"{quality.observed_days}/{quality.days}",
     "Missing all-provider days":quality.missing_days,"Missing provider-days":quality.missing_provider_days,
     "Unassigned charge rows":f"{quality.unassigned_rows:,} of {quality.charge_rows:,}",
     "Net unassigned effective cost":quality_money(quality.net_unassigned,currency)},
    findings,report_container=cover.report_area,kpis=cover.report_kpis,
    full_scope=tuple(params)==insight_params,scope_reason="Resource drill-down filters are applied",
    tables=(report_table("Observed provider billing coverage",quality_providers,note=QUALITY_NOTE),
            report_table("Missing date intervals (global billing scope)",quality_gaps,limit=30,
                         note="A missing row is not verified zero cost or an ingestion error.")))
