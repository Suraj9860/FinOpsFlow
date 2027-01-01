import streamlit as st
from hashlib import sha256
import plotly.graph_objects as go
import pandas as pd
from common.premium_theme import kpi, insight_panels, palette
from common.presentation import compact,money,chart,COLORS
from common.executive_summary import calculate
from common.business_insights import executive_insights
from common.sql_analytics import query, aggregate
from common.smart_periods import previous_dates, period_label
from common.smart_comparison import delta_indicator
from common.management_reporting import kpi_snapshot, report_table
from common.interactive_analytics import (provider_observations,provider_totals,provider_figure,
    provider_recommendation,scope_key,PROVIDER_LIMIT)
from common.export_safety import safe_csv
from common.dashboard_overview import empty_chart

def render_executive(ctx,k,providers,services,monthly):
    where,params,rev,currency=ctx
    start,end=params[1:3]
    tag=sha256(repr((rev,params[:3],tuple(sorted(params[3:])))).encode()).hexdigest()[:20]
    cards_area=st.container()
    charts_area=st.container()
    insights_area=st.container()
    report_area=st.container()
    with st.expander('Executive assumptions · savings scenario & budget',expanded=False):
        a,b=st.columns(2)
        rate=a.slider('Hypothetical reduction (%)',0,50,10,key='executive_rate050',help='Applied to five largest positive-net provider/service groups in latest fully selected and observed month; not confirmed savings.')
        budget=b.number_input(f'Selected-period budget ({currency})',min_value=0.0,value=0.0,step=1000.0,key='executive_budget050_'+tag,help='Set a budget covering the entire selected period and providers. Zero means not configured.')
        st.caption('Anomaly count uses robust baseline, 3.5 threshold, increases only; it is not a live alert count.')
    result=calculate(ctx,query,rate,budget)
    delta=result['delta']
    prior_label=period_label(*previous_dates(start,end))
    spend_indicator=delta_indicator(delta,prior_label,lower_is_better=True)
    savings=result['savings']; month=result['scenario_month']
    util=result['utilization']; flagged=result['flagged']
    items=[
        ('Total Cloud Spend',compact(result['total'],currency),'Net effective spend · includes credits'),
        ('Modeled Savings',compact(savings,currency) if savings is not None else 'N/A',
         f'{rate}% assumption · {month:%b %Y} / month' if month else 'Requires a fully observed calendar month'),
        ('Budget Utilization',f'{util:.1f}%' if util is not None else '—',
         'Set budget in assumptions' if budget<=0 else 'Incomplete provider coverage' if util is None else 'Over budget' if util>100 else 'Within selected-period budget'),
        ('Flagged Anomaly Days',str(flagged) if flagged is not None else 'N/A',
         f'{result["coverage"]} evaluated days · robust baseline'),
    ]
    comparisons=[spend_indicator,None,None,None]
    for col,item,tone,comparison in zip(cards_area.columns(4),items,('blue','green','purple','amber'),comparisons):
        kpi(col,*item,tone,'',comparison=comparison)
    mode=charts_area.radio('Cloud spend trend view',['Spend','Provider comparison','Forecast'],horizontal=True,label_visibility='collapsed',key='trend_mode050')
    comparison_table=None
    comparison_settings={}
    observation=None
    grain=None
    chosen=[]
    basis='effective'
    if mode=='Provider comparison':
        with charts_area:
            a,b=st.columns([3,1])
            available=list(params[3:])
            ranking=list(providers.category)
            default=[p for p in ranking if p in available]+[p for p in available if p not in ranking]
            chosen=a.multiselect('Providers to compare',available,default=default[:PROVIDER_LIMIT],
                                 max_selections=PROVIDER_LIMIT,key='compare054_'+scope_key(ctx),
                                 help='Compare up to eight selected billing providers; global billing filters stay unchanged.')
            basis=b.selectbox('Comparison cost basis',['effective','billed'],
                              format_func=str.title,key='compare054_basis_'+scope_key(ctx))
            if chosen:
                try:
                    grain,observation=provider_observations(ctx,query,chosen)
                except ValueError as error:
                    st.warning(str(error))
            comparison_settings={"Comparison providers":chosen or "None",
                                 "Comparison cost basis":basis,
                                 "Comparison granularity":grain or "Unavailable"}
    left,right=charts_area.columns([3,2],gap='medium')
    with left:
        if mode=='Provider comparison':
            fig=provider_figure(observation,grain,basis,currency) if observation is not None else empty_chart(
                "Provider cost trend","Choose comparison providers and a supported date range")
            chart(fig,315)
        else:
            is_daily=mode=='Spend' and (end-start).days+1<=62
            spend_series=aggregate('ChargePeriodStart',ctx).sort_values('category') if is_daily else monthly
            if is_daily:
                spend_series=(spend_series.set_index('category').reindex(pd.date_range(start,end,freq='D'))
                              .rename_axis('category').reset_index())
            tooltip_date='%d %b %Y' if is_daily else '%b %Y'
            fig=go.Figure()
            fig.add_trace(go.Scatter(x=spend_series.category,y=spend_series.effective,mode='lines+markers',name='Effective spend',line=dict(color='#42d4ff',width=3),marker=dict(size=7,color='#69deff',line=dict(width=1,color='#c0f3ff')),fill='tozeroy',fillcolor='rgba(124,77,255,.25)',hovertemplate='%{x|'+tooltip_date+'}<br>'+currency+' %{y:,.2f}<extra></extra>'))
            if mode=='Forecast':
                predictions=result['projection']
                if predictions:
                    fig.add_trace(go.Scatter(x=[x[0] for x in predictions],y=[float(x[1]) for x in predictions],name='3-month average projection',mode='lines+markers',line=dict(color='#bb91ff',dash='dash',width=3)))
                else: st.caption('Forecast needs three consecutive fully observed months across selected providers.')
            fig.update_layout(title='Cloud Spend Trend'+(' · illustrative forecast' if mode=='Forecast' else ' · daily' if is_daily else ''),hovermode='x unified',showlegend=mode=='Forecast',yaxis_title=None,xaxis_title=None,legend=dict(orientation='h',y=-.2))
            if is_daily:
                fig.update_xaxes(range=[pd.Timestamp(start)-pd.Timedelta(days=1),pd.Timestamp(end)+pd.Timedelta(days=1)])
            fig.update_xaxes(tickformat='%d %b' if is_daily else '%b %y',automargin=True)
            fig.update_yaxes(tickprefix=currency+' ',tickformat='~s',automargin=True)
            chart(fig,285)
    with right:
        amounts=providers.effective
        if (amounts>=0).all() and amounts.sum()>0:
            total=float(amounts.sum())
            labels=[f'{r.category} · {float(r.effective)/total:.1%} · {compact(r.effective,currency)}' for r in providers.itertuples(index=False)]
            fig=go.Figure(go.Pie(labels=labels,values=amounts,hole=.65,sort=False,textinfo='none',
                marker=dict(colors=[COLORS.get(str(x),'#a485ff') for x in providers.category],line=dict(color=palette()['surface'],width=1)),
                customdata=providers.category,hovertemplate='%{customdata}<br>'+currency+' %{value:,.2f}<br>%{percent}<extra></extra>'))
            fig.add_annotation(x=.5,y=.5,xref='paper',yref='paper',showarrow=False,text='<b>'+compact(total,currency)+'</b><br>Total Spend',font=dict(size=14))
            fig.update_layout(legend=dict(orientation='v',y=.5,yanchor='middle',x=1.025) if len(providers)<=4 else dict(orientation='h',y=-.12,x=.5,xanchor='center'))
        else:
            fig=go.Figure(go.Bar(x=providers.category,y=amounts,marker_color=[COLORS.get(str(x),'#a485ff') for x in providers.category]))
        fig.update_layout(title='Effective spend · all selected providers' if mode=='Provider comparison' else 'Spend by Cloud Provider')
        chart(fig,315 if mode=='Provider comparison' else 285)
    if observation is not None:
        totals=provider_totals(observation)
        with charts_area:
            st.caption('Provider comparison uses observed signed costs only. Missing buckets are gaps, not zero; partially observed buckets are labeled in hover details. The portfolio cards retain the full global scope.')
            st.dataframe(totals,hide_index=True,width="stretch",column_config={
                "provider":"Provider","billed":st.column_config.NumberColumn(f"Billed ({currency})",format="%.2f"),
                "effective":st.column_config.NumberColumn(f"Effective ({currency})",format="%.2f"),
                "observed_days":"Observed days","expected_days":"Selected days","records":"Charge rows"})
            st.download_button('Export provider comparison',safe_csv(observation),'provider_comparison.csv','text/csv',
                               key='comparison054_export_'+scope_key(ctx,basis,tuple(chosen)),on_click="ignore")
            lead,incomplete=provider_recommendation(totals,basis)
            if lead is not None:
                st.info(f"Highest observed {basis} cost among compared providers: {lead.provider} ({money(lead[basis],currency)}). Review service mix, usage and pricing. Higher costs alone do not establish waste.")
            if incomplete:
                st.warning("Incomplete observed-day coverage for: "+", ".join(incomplete)+". Review source coverage before drawing comparisons.")
        comparison_table=report_table("Provider comparison (selected series)",[
             {"Provider":r.provider,"Billed cost":money(r.billed,currency) if pd.notna(r.billed) else "Unavailable",
              "Net effective cost":money(r.effective,currency) if pd.notna(r.effective) else "Unavailable",
              "Observed days":f"{r.observed_days}/{r.expected_days}","Charge rows":r.records}
             for r in totals.itertuples(index=False)],
             note="Compared providers are a supplementary view within the global scope. Missing observations are not zero cost; amounts are signed.")
    findings=executive_insights(k,providers,services,monthly,currency)
    # Include a scoped, explicit savings scenario recommendation, not a verified opportunity.
    if savings is not None:
        lead=result['scenario_rows'][0]
        from common.business_insights import finding
        findings=[findings[0],finding('Modeled savings scenario',
              f'{money(savings,currency)} modeled monthly reduction in {month:%B %Y}, applying a hypothetical {rate}% to up to five positive-net service groups.',
              f'Investigate {lead["provider"]} / {lead["service"]}; {lead["investigation"]} Validate utilization and pricing before change.',
              'Scenario only, not verified savings.'),*findings[1:]]
    report_findings=[dict(row) for row in findings]
    # Concise cover-page findings; the complete evidence narrative and exports remain below.
    findings[0] = dict(findings[0],business_insight=f"{int(k.records):,} billing records represent {compact(k.effective,currency)} in net effective spend. Accounting differences are not verified savings.")
    if savings is not None:
        findings[1] = dict(findings[1],business_insight=f"{compact(savings,currency)} / month modeled at {rate}% on up to five positive-net groups in {month:%b %Y}.")
    pos=providers[providers.effective.gt(0)].sort_values('effective',ascending=False)
    for i,r in enumerate(findings):
        if r['finding']=='Provider concentration' and not pos.empty:
            leader=pos.iloc[0]
            findings[i]=dict(r,business_insight=f"{leader.category} leads positive-net provider spend at {compact(leader.effective,currency)} ({float(leader.effective)/float(pos.effective.sum()):.1%} of positive-net provider groups).")
    a,b=insights_area.columns([1,1.12],gap='medium')
    insight_panels(a,b,findings)
    insights_area.caption('Net effective cost includes credits. Trend buckets may be partial; modeled reductions and anomaly flags are investigation aids.')

    tables=(report_table("Provider spending in selected scope",[
        {"Provider":r.category,"Billed cost":money(r.billed,currency),
         "Net effective cost":money(r.effective,currency),"Charge rows":f"{int(r.records):,}"}
        for r in providers.itertuples(index=False)],note="Signed amounts; billed minus effective cost is not verified savings."),)
    if comparison_table is not None:
        tables=(*tables,comparison_table)
    assumptions={"Analysis":"Selected-period overview; separate detailed reports retain their own controls",
                 "Hypothetical reduction (%)":rate,"Scenario month":month.strftime("%B %Y") if month else "Unavailable",
                 "Selected-period budget":money(budget,currency) if budget>0 else "Not configured",
                 "Anomaly policy":"Robust baseline; threshold 3.5; increases only",
                 "Trend view":mode,**comparison_settings}
    return report_area,kpi_snapshot(items,comparisons),assumptions,report_findings,tables,delta
