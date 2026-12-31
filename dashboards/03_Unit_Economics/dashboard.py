import streamlit as st
import pandas as pd
import plotly.express as px
from common.sql_analytics import filters, query
from common.presentation import chart, compact, money
from common.unit_economics import daily_economics, summarize, totals, monthly_changes, export_table
from common.dashboard_overview import DashboardOverview
from common.business_insights import unit_insights, render_insights
from common.smart_comparison import prior_period

cover=DashboardOverview()

st.warning("Simulated 2025 operational telemetry. These are scenario results, not measured customer economics.")
where, params, rev, currency = filters()
from common.sql_analytics import selected_import
if selected_import() is not None:
    st.info("Unit economics requires measured operational telemetry. The existing simulated 2025 customer model is available with the Demo dataset only. Switch to Demo in the sidebar.")
    st.stop()
billing_sql="SELECT ChargePeriodStart AS day, sum(EffectiveCost) AS cost FROM billing"+where+" GROUP BY 1 ORDER BY 1"
billing = query(billing_sql, params, rev)
if billing.empty:
    st.info("No billing observations match the filters.")
    st.stop()

all_providers = query("SELECT DISTINCT ProviderName FROM billing WHERE BillingCurrency=?",
                      (currency,), rev).iloc[:,0].tolist()
full_provider_scope = set(params[3:]) == set(all_providers)
revenue_enabled = currency == "USD" and full_provider_scope

with st.expander("Simulation assumptions", expanded=False):
    a,b,c = st.columns(3)
    multiplier = a.slider("Premium relative cost intensity", 1.0, 5.0, 2.0, .25,
                          help="1 = equal cost per user-day. 2 = premium user-days receive twice the allocation weight.")
    interval = b.selectbox("Trend interval", ["Auto","Daily","Weekly","Monthly"], index=0,
                           help="Auto uses daily trends for up to 62 days, otherwise monthly.")
    granularity = ("Daily" if (params[2]-params[1]).days+1<=62 else "Monthly") if interval=="Auto" else interval
    price = c.number_input("Revenue per premium user-day (USD)", min_value=0.0,
                          max_value=1000.0, value=2.50, step=.25, disabled=not revenue_enabled)
    st.caption("Allocation = user-days × relative intensity; total API calls = 42 × active user-days. "
               "Premium users are a simulated 22% of active users. No actual usage measurements or customer identities.")
try:
    daily = daily_economics(billing, multiplier, price)
except (ValueError, ArithmeticError) as e:
    st.error(str(e))
    st.stop()

s = totals(daily)
days = int(s.observed_days)
selected_days = (params[2]-params[1]).days+1
if days < selected_days:
    st.warning(f"{days} of {selected_days} selected calendar days contain billing observations. Missing days are excluded, not treated as zero.")
if not full_provider_scope:
    st.info("Only selected provider costs are included; denominators still represent all simulated business activity. Revenue contribution is hidden for this partial cost scope.")
if currency != "USD":
    st.info("Revenue contribution is unavailable outside USD; no currency conversion is assumed.")

def fmt(value, digits=4):
    return "N/A" if pd.isna(value) else f"{currency} {value:,.{digits}f}"

comparison = monthly_changes(daily)
prior=prior_period((where,params,rev,currency),query)
previous=None
if prior.covered:
    try:
        previous=totals(daily_economics(query(billing_sql,prior.params,rev),multiplier,price))
    except (ValueError,ArithmeticError):
        # Demo operational telemetry is defined for 2025 only.
        previous=None
ratio_fields=("cost_per_active_day","cost_per_premium_day","cost_per_standard_day","cost_per_1000_calls")
cover.cards([
    ("Cost / Active User-Day",fmt(s.cost_per_active_day),"Modeled activity · aggregate ratio"),
    ("Cost / Premium User-Day",fmt(s.cost_per_premium_day),"Modeled activity · aggregate ratio"),
    ("Cost / Standard User-Day",fmt(s.cost_per_standard_day),"Modeled activity · aggregate ratio"),
    ("Cost / 1,000 API Calls",fmt(s.cost_per_1000_calls),"Modeled activity · aggregate ratio"),
],comparisons=[prior.indicator(s[key],previous[key] if previous is not None else None,True,
                              reason="Comparable modeled telemetry is unavailable" if prior.covered and previous is None else None)
               for key in ratio_fields])
series=summarize(daily,granularity)
labels={"cost_per_active_day":"All active users","cost_per_premium_day":"Premium users",
        "cost_per_standard_day":"Standard users"}
trend=series.rename(columns=labels)
cover.charts(
    px.line(trend,x="period",y=list(labels.values()),markers=granularity!="Daily",
        title=f"{granularity} unit cost trend",labels={"period":"Period starting","value":f"Cost / user-day ({currency})","variable":"User segment"},
        color_discrete_sequence=["#38BDF8","#A78BFA","#34D399"]).update_layout(legend=dict(orientation="h",y=-.17)).update_xaxes(title=None),
    px.area(series,x="period",y="cost_per_1000_calls",title=f"{granularity} API efficiency",
        labels={"period":"Period starting","cost_per_1000_calls":f"Cost / 1,000 calls ({currency})"},
        color_discrete_sequence=["#A78BFA"]).update_xaxes(title=None),
    "Modeled operational telemetry, not measured customers. Period ratios use aggregate cost divided by aggregate modeled activity.")
findings=unit_insights(s,comparison,currency,selected_days,full_provider_scope,revenue_enabled)
cover.insights(findings)
st.divider()
st.header("Detailed unit economics")
a,b,c=st.columns(3)
a.metric("Average daily active users", f"{s.active/days:,.0f}")
b.metric("API requests", f"{int(s.api_calls):,}")
c.metric("Observed billing days", f"{days}/{selected_days}")
st.caption(f"{int(s.active):,} active user-days · {int(s.premium):,} premium user-days. User-days are not unique users.")
if comparison:
    st.caption(f"MoM reference: {comparison[1]:%b %Y} versus {comparison[0]:%b %Y}.")
else:
    st.caption("MoM unavailable: select two consecutive complete observed months.")
st.caption("Each period uses total cost divided by total activity, not the average of daily ratios. Partial periods are included and marked in exports.")

st.subheader("Cloud cost allocation")
alloc = pd.DataFrame({"Segment":["Standard","Premium"],
                      "Allocated cost":[s.standard_cost_cents/100,s.premium_cost_cents/100]})
a,b = st.columns(2)
with a:
    chart(px.bar(alloc,x="Segment",y="Allocated cost",color="Segment",
                 color_discrete_sequence=["#34D399","#A78BFA"],
                 labels={"Allocated cost":f"Allocated cost ({currency})"}), 300)
with b:
    st.metric("Total effective cost",compact(s.cost_cents/100,currency),help=money(s.cost_cents/100,currency))
    variance = int(s.cost_cents-s.premium_cost_cents-s.standard_cost_cents)
    st.metric("Allocation reconciliation",money(variance/100,currency))
    st.caption("Daily premium allocation is rounded to cents; standard receives the remainder, including signed credits.")
if revenue_enabled:
    st.subheader("Illustrative premium cloud contribution")
    revenue=s.premium_revenue_cents/100
    pc=s.premium_cost_cents/100
    a,b,c=st.columns(3)
    for col,label,value in [(a,"Simulated revenue",revenue),(b,"Allocated cloud cost",pc),(c,"Revenue less cloud cost",revenue-pc)]:
        col.metric(label,compact(value,currency),help=money(value,currency))
    st.caption("Not profit or gross margin: other business expenses, real pricing, and non-cloud costs are not included.")
    r=series.assign(revenue=series.premium_revenue_cents/100, allocated_cost=series.premium_cost_cents/100)
    chart(px.bar(r,x="period",y=["revenue","allocated_cost"],barmode="group",
                 labels={"period":"Period starting","value":"USD","variable":"Measure"}), 320)

st.subheader("Report & data")
report=export_table(series,currency,params[3:],multiplier,price,revenue_enabled)
daily_report=export_table(summarize(daily,"Daily"),currency,params[3:],multiplier,price,revenue_enabled)
config={k:st.column_config.NumberColumn(k.replace("_"," ").title(),format="%.4f")
        for k in labels}
config["cost_per_1000_calls"]=st.column_config.NumberColumn("Cost per 1,000 calls",format="%.4f")
st.dataframe(report, width="stretch", hide_index=True, column_config=config)
a,b=st.columns(2)
a.download_button("Export selected-period summary",report.to_csv(index=False),"unit_economics_summary.csv","text/csv")
b.download_button("Export daily detail",daily_report.to_csv(index=False),"unit_economics_daily.csv","text/csv")

# FinOpsFlow v0.4.8: business insights and reporting
render_insights("Unit Economics", params, rev, "Effective cost",
    {"Telemetry": "Simulated 2025 activity; not measured customers",
     "Observed days": days, "Selected calendar days": selected_days,
     "Full provider scope": full_provider_scope, "Premium intensity": multiplier,
     "Premium price per user-day USD": price if revenue_enabled else "Disabled",
     "Trend interval": granularity},
    findings,report_container=cover.report_area,kpis=cover.report_kpis)
