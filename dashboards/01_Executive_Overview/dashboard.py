from common.export_safety import safe_csv
import streamlit as st
import plotly.express as px
import pandas as pd
from common.period_metrics import complete_months, growth_percent, previous_window
from common.sql_analytics import filters, query, aggregate
from common.presentation import COLORS, money, metric, chart

from common.sql_analytics import provenance
ctx=filters()
where,params,rev,currency=ctx
k=query('SELECT count(*) AS records, sum(BilledCost) AS billed, sum(EffectiveCost) AS effective FROM billing'+where,params,rev).iloc[0]
if not k.records:
    st.warning('No matching records'); st.stop()
providers=aggregate('ProviderName',ctx)
monthly=aggregate("date_trunc('month', ChargePeriodStart)",ctx).sort_values('category')
services=aggregate('ServiceName',ctx)
from common.executive_view import render_executive
render_executive(ctx,k,providers,services,monthly)
st.divider()
st.header('Detailed financial analysis')
days=(params[2]-params[1]).days+1
cols=st.columns(3)
metric(cols[0],'Total billed cost',k.billed,currency)
metric(cols[1],'Total effective cost',k.effective,currency)
metric(cols[2],'Billed minus effective',k.billed-k.effective,currency)
cols=st.columns(3)
metric(cols[0],'Average daily effective cost',k.effective/days,currency)
cols[1].metric('Billing records',f'{int(k.records):,}')
cols[2].metric('Cloud providers',len(providers))
st.caption('Billed minus effective cost is an accounting difference, not verified savings.')
st.subheader('Period comparison')
full = complete_months(monthly, params[1], params[2])
prev_start, prev_end = previous_window(params[1], params[2])
prior = query('SELECT count(*) AS records, sum(EffectiveCost) AS effective FROM billing'+where, (currency, prev_start, prev_end, *params[3:]), rev).iloc[0]
bounds = query('SELECT min(ChargePeriodStart) AS lo, max(ChargePeriodStart) AS hi FROM billing WHERE BillingCurrency=? AND ProviderName IN ('+','.join('?' for _ in params[3:])+')', (currency,*params[3:]), rev).iloc[0]
a,b,c = st.columns(3)
change = growth_percent(full.iloc[-1].effective, full.iloc[-2].effective) if len(full)>=2 and full.iloc[-1].category.to_period('M')-1 == full.iloc[-2].category.to_period('M') else None
a.metric('Latest complete month growth', f'{change:+.2f}%' if change is not None else 'N/A')
comparison = growth_percent(k.effective, prior.effective) if prior.records and pd.notna(bounds.lo) and bounds.lo.date()<=prev_start else None
b.metric('Previous equal-length period growth', f'{comparison:+.2f}%' if comparison is not None else 'N/A', help=f'Comparison: {prev_start} to {prev_end}; unavailable if history is insufficient or baseline is nonpositive.')
ytd_start = params[2].replace(month=1,day=1)
ytd = query('SELECT count(*) AS records,sum(EffectiveCost) AS effective FROM billing'+where,(currency,ytd_start,params[2],*params[3:]),rev).iloc[0]
if ytd.records and pd.notna(bounds.lo) and bounds.lo.date()<=ytd_start:
    metric(c,'YTD effective cost',ytd.effective,currency)
else:
    c.metric('YTD effective cost','N/A')
st.caption('YTD uses January 1 through the selected end date, independent of the selected start date. Comparisons use selected providers and currency; missing history is not treated as zero.')
quarterly = monthly.assign(quarter=monthly.category.dt.to_period('Q').astype(str)).groupby('quarter',as_index=False)[['billed','effective']].sum()
chart(px.bar(quarterly,x='quarter',y=['billed','effective'],barmode='group',title='Quarterly expenditure (selected dates; edge quarters may be partial)',labels={'quarter':'Quarter','value':f'Cost ({currency})'},color_discrete_sequence=['#38BDF8','#A78BFA']))
if not full.empty:
    low=full.loc[full.effective.idxmin()]
    st.write(f'Lowest complete-month effective cost: **{low.category:%B %Y}** ({money(low.effective,currency)}).')
if change is not None and change>0:
    st.write('Recommended investigation: compare service and resource spending in the latest two complete months to identify growth drivers.')
chart(px.line(monthly,x='category',y=['billed','effective'],markers=True,title='Monthly cloud expenditure',labels={'category':'Billing month','value':f'Cost ({currency})','variable':'Cost measure'},color_discrete_sequence=['#38BDF8','#A78BFA']))
a,b=st.columns(2)
with a:
    if (providers.effective>=0).all() and providers.effective.sum()>0:
        chart(px.pie(providers,names='category',values='effective',hole=.55,color='category',color_discrete_map=COLORS,title='Effective cost by provider'))
    else:
        chart(px.bar(providers,x='category',y='effective',title='Net effective cost by provider'))
with b:
    chart(px.bar(services.head(5),x='effective',y='category',orientation='h',title='Top five services',labels={'category':'Service','effective':f'Effective cost ({currency})'}).update_yaxes(autorange='reversed'))
st.subheader('Executive insights')
lead=providers.iloc[0]; peak=monthly.loc[monthly.effective.idxmax()]
st.write(f'Highest-cost provider: **{lead.category}** ({money(lead.effective,currency)}). Highest spending month in selection: **{peak.category:%B %Y}** ({money(peak.effective,currency)}).')
# Compare only complete consecutive calendar months.
full=monthly[monthly.category.apply(lambda x: x.date()>=params[1] and (x + __import__('pandas').offsets.MonthEnd(0)).date()<=params[2])]
if len(full)>=2:
    prev,last=full.iloc[-2],full.iloc[-1]
    if (last.category.year*12+last.category.month)-(prev.category.year*12+prev.category.month)==1 and prev.effective>0:
        growth=(last.effective/prev.effective-1)*100
        st.write(f'Latest complete month ({last.category:%B %Y}) effective cost changed **{growth:+.2f}%** versus {prev.category:%B %Y}.')
st.download_button('Export monthly summary',safe_csv(monthly),'monthly_summary.csv','text/csv')

# FinOpsFlow v0.4.6: monthly cost variance
from common.cost_variance import render_cost_variance
render_cost_variance(ctx)

# FinOpsFlow v0.4.5: budget planning
from common.budget_planning import render_budget_planning
render_budget_planning(ctx)

# FinOpsFlow v0.4.8: business insights and reporting
from common.business_insights import executive_insights, render_insights
render_insights("Executive Overview", params, rev, "Effective and billed cost",
    {"Analysis": "Selected-period overview; separate variance and forecast reports retain their own controls"},
    executive_insights(k, providers, services, monthly, currency))
