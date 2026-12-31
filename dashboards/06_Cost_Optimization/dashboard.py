from common.export_safety import safe_csv
import pandas as pd
import plotly.express as px
import streamlit as st
from common.sql_analytics import filters, query, aggregate
from common.optimization import scenario, growth, recommendation, priority_band
from common.presentation import compact, COLORS, chart
from common.dashboard_overview import DashboardOverview, distribution_chart, empty_chart
from common.business_insights import optimization_insights, render_insights
from common.smart_comparison import prior_period
from common.sql_analytics import provenance

ctx = filters()
where, params, rev, currency = ctx
overview_tab, actions_tab=st.tabs(["Cost optimization & savings", "FinOps Action Center"])
with overview_tab:
    cover=DashboardOverview()
    money = lambda x: f'{currency} {x:,.2f}'
    summary_sql=f"SELECT sum(EffectiveCost) AS net, sum(CASE WHEN EffectiveCost>0 THEN EffectiveCost ELSE 0 END) AS positive, sum(CASE WHEN ChargeCategory='Credit' THEN EffectiveCost ELSE 0 END) AS credits FROM billing {where}"
    summary=query(summary_sql,params,rev).iloc[0]
    if pd.isna(summary.net):
        st.info('No billing records match these filters.'); st.stop()
    services = query(f'SELECT ProviderName AS provider, ServiceName AS service, sum(EffectiveCost) AS cost FROM billing {where} GROUP BY 1,2 ORDER BY cost DESC', params, rev)
    resources = query(f'SELECT ProviderName AS provider, ServiceName AS service, ResourceId AS resource, sum(EffectiveCost) AS cost FROM billing {where} GROUP BY 1,2,3 ORDER BY cost DESC', params, rev)
    st.divider()
    st.header('Detailed optimization & planning')

    def show_table(data):
        config = {}
        for name in data.columns:
            if name in ('cost','billed','effective','previous','current','change'):
                config[name]=st.column_config.NumberColumn(name.title(),format=f'{currency} %.2f')
            elif name in ('share_pct','growth_pct'):
                config[name]=st.column_config.NumberColumn(name.replace('_pct',' (%)').title(),format='%.2f%%')
        st.dataframe(data, column_config=config, hide_index=True)
    st.subheader('Optimization investigation priorities')
    positive = services[services.cost>0].copy()
    if not positive.empty:
        positive['share_pct'] = positive.cost / positive.cost.sum()*100
        positive['priority'] = range(1,len(positive)+1)
        positive['action'] = positive.service.map(recommendation)
        positive['investigation_band'] = positive.share_pct.map(priority_band)
        st.caption('Investigation bands by positive net service cost share: High ≥10%, Medium ≥5%, Low <5%. Not a risk or savings score.')
        positive['label'] = positive.provider + ' / ' + positive.service
        chart(px.bar(positive.head(10).sort_values('cost'), x='cost', y='label', color='provider', orientation='h',
            title='Top 10 service investigation priorities',labels={'cost':f'Effective cost ({currency})','label':'Service'},
            color_discrete_map=COLORS).update_yaxes(categoryorder='array',categoryarray=positive.head(10).sort_values('cost').label.tolist()))
        top=positive.iloc[0]
        st.write(f"Highest priority by positive net service cost: **{top.label}** ({money(top.cost)}; {top.share_pct:.1f}% of positive net service costs).")
        show_table(positive.drop(columns='label'))
        st.download_button('Export investigation priorities', safe_csv(positive.drop(columns='label')), 'optimization_priorities.csv','text/csv')
    st.subheader('Provider comparison')
    providers=aggregate('ProviderName',ctx)
    chart(px.bar(providers,x='category',y=['billed','effective'],barmode='group',title='Billed vs effective cost by provider',labels={'category':'Provider','value':f'Cost ({currency})','variable':'Cost measure'}))
    show_table(providers)
    st.subheader('Highest-cost resources')
    show_table(resources.head(20))
    st.download_button('Export resource costs',safe_csv(resources),'optimization_resources.csv','text/csv')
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
            show_table(comparison.sort_values('change',ascending=False))
        else: st.info('Both months require billing observations.')
    else: st.info('Select at least two complete calendar months.')
    # FinOpsFlow v0.4.7: portfolio savings planner
    from common.optimization_planner import render_optimization_planner
    insight_scenario = render_optimization_planner(ctx)

    # FinOpsFlow v0.4.8: business insights and reporting
    from decimal import Decimal
    insight_scope = {"Main analysis": "Selected-period positive net effective service costs"}
    insight_basis = "Effective cost (main)"
    if insight_scenario is not None:
        insight_month, insight_scenario_basis, insight_rows, insight_summary = insight_scenario
        insight_basis += "; "+insight_scenario_basis+" (scenario)"
        insight_scope.update({
            "Scenario month": insight_month.strftime("%Y-%m"),
            "Scenario rate by provider/service (%)": [
                {"provider": r["provider"], "service": r["service"], "rate": str(r["rate"])}
                for r in insight_rows],
            "One-time implementation cost": str(Decimal(insight_summary["implementation_cents"])/100),
            "Annualization": "12 identical months, immediate reduction, no recurring cost",
        })
    else:
        insight_scope["Scenario"] = "Unavailable under current controls"
    modeled=insight_scenario[3]["monthly_reduction_cents"]/100 if insight_scenario is not None else None
    prior=prior_period(ctx,query)
    previous=query(summary_sql,prior.params,rev).iloc[0] if prior.covered else None
    cover.cards([
        ("Net Effective Cost",compact(summary.net,currency),"Signed net effective cost · all selected dates"),
        ("Modeled Monthly Savings",compact(modeled,currency) if modeled is not None else "N/A",
         f"{insight_scenario[0]:%b %Y} · {insight_scenario[1]} · hypothetical" if insight_scenario is not None else "Set a valid monthly scenario below"),
        ("Positive Charge Cost",compact(summary.positive,currency),"Sum of positive effective charge rows"),
        ("Net Credit Cost",compact(summary.credits,currency),"Effective costs in the Credit category"),
    ],comparisons=[
        prior.indicator(summary.net,previous.net if previous is not None else None,True),
        None,
        prior.indicator(summary.positive,previous.positive if previous is not None else None,True),
        None,
    ])
    if positive.empty:
        primary=empty_chart("Top Optimization Priorities","No positive net service groups")
    else:
        top=positive.head(6).sort_values("cost")
        primary=px.bar(top,x="cost",y="label",color="provider",orientation="h",
            title="Top Positive-Net Service Costs",labels={"cost":f"Net effective cost ({currency})","label":""},
            color_discrete_map=COLORS).update_layout(showlegend=False).update_yaxes(
            categoryorder="array",categoryarray=top.label.tolist()).update_xaxes(title=None,tickprefix=currency+" ",tickformat="~s")
    cover.charts(primary,distribution_chart(providers.category,providers.effective,currency,"Effective Spend by Provider"),
        "Cost rankings indicate investigation priorities, not measured savings opportunities.")
    findings=optimization_insights(services,insight_scenario,currency)
    cover.insights(findings)
    render_insights("Cost Optimization", params, rev, insight_basis,
        insight_scope, findings,report_container=cover.report_area,kpis=cover.report_kpis)

with actions_tab:
    from common.action_center_view import render_action_center
    render_action_center(ctx)
