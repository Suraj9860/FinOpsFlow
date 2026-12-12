import streamlit as st
import plotly.express as px
from common.sql_analytics import filters, query, aggregate
from common.presentation import COLORS, money, metric, chart

st.title('Executive Overview')
st.caption('FinOpsFlow | Synthetic development billing | DuckDB analytics')
ctx=filters()
where,params,rev,currency=ctx
k=query('SELECT count(*) AS records, sum(BilledCost) AS billed, sum(EffectiveCost) AS effective FROM billing'+where,params,rev).iloc[0]
if not k.records:
    st.warning('No matching records'); st.stop()
providers=aggregate('ProviderName',ctx)
monthly=aggregate("date_trunc('month', ChargePeriodStart)",ctx).sort_values('category')
services=aggregate('ServiceName',ctx)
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
st.download_button('Export monthly summary',monthly.to_csv(index=False),'monthly_summary.csv','text/csv')
