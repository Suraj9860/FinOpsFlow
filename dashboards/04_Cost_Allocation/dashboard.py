from common.export_safety import safe_csv
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from common.sql_analytics import filters, query
from common.presentation import chart, compact, money, COLORS, SERIES
from common.cost_allocation import METHODS, allocate_months, recipients, summarize, display_amounts, export, classify
from common.dashboard_overview import DashboardOverview, distribution_chart
from common.business_insights import allocation_insights, render_insights
from common.smart_comparison import prior_period

cover=DashboardOverview()

from common.sql_analytics import provenance
st.info(provenance()+". Allocations are modeled showback amounts, not actual departmental invoices.")
where, params, rev, currency = filters()
basis_label = st.radio("Cost basis", ["Effective cost", "Billed cost"], horizontal=True)
basis = {"Effective cost": "EffectiveCost", "Billed cost": "BilledCost"}[basis_label]
# The warehouse stores costs at two decimal places. Cast exact SQL totals to integer cents.
billing_sql=(f"SELECT date_trunc('month', ChargePeriodStart) AS period, BusinessUnit AS unit, "
             f"CAST(sum({basis}) * 100 AS BIGINT) AS cost_cents FROM billing"+where+" GROUP BY 1,2 ORDER BY 1,2")
billing=query(billing_sql,params,rev)
if billing.empty:
    st.warning("No records match the filters.")
    st.stop()
try:
    units = recipients(billing)
except ValueError as e:
    st.error(str(e))
    st.stop()
with st.expander("Allocation policy", expanded=False):
    method = st.radio("Distribution method", METHODS, horizontal=True)
    if method == "Direct cost weighted":
        st.caption("Each month's shared net cost is split in proportion to positive direct costs in that month. No positive direct costs: keep the shared pool unallocated.")
    elif method == "Equal split":
        st.caption("Each month is split equally across all named business units observed anywhere in the selected period, even if a unit has no direct cost that month.")
    else:
        st.caption("Custom weights apply to every selected month across the named units in the selected period. Zero-weight units receive no shared cost.")
    custom = None
    if method == "Custom weights":
        custom = {}
        if units:
            cols = st.columns(min(3, len(units)))
            for i, unit in enumerate(units):
                custom[unit] = cols[i % len(cols)].number_input(
                    f"{unit} weight", min_value=0.0, max_value=10000.0,
                    value=1.0, step=0.5, key="alloc042_"+unit)
        if not any(custom.values()):
            st.warning("No positive custom weights: shared costs will be retained, not lost.")
    st.caption("Only Shared Services is distributed. Blank or unknown owners remain unassigned. Providers are pooled within the selected scope. Each month is reconciled to integer cents.")
try:
    detail, audit = allocate_months(billing, method, custom)
except (ValueError, ArithmeticError) as e:
    st.error(str(e))
    st.stop()
summary = summarize(detail)
totals = audit.sum(numeric_only=True)
prior=prior_period((where,params,rev,currency),query)
prior_source=prior_pool=prior_distributed=None
distribution_reason=None
if prior.covered:
    prev_billing=query(billing_sql,prior.params,rev)
    prior_source=int(prev_billing.cost_cents.sum())
    prior_pool=int(prev_billing.loc[prev_billing.unit.map(lambda u:classify(u)[0]).eq("Shared pool"),"cost_cents"].sum())
    if method=="Custom weights" and set(recipients(prev_billing))!=set(custom):
        distribution_reason="The prior recipient set differs; current custom weights are not comparable"
    else:
        _,prev_audit=allocate_months(prev_billing,method,custom)
        prior_distributed=int(prev_audit.shared_distributed_cents.sum())
cover.cards([
    ("Total Cloud Cost",compact(int(totals.source_cents)/100,currency),basis_label+" · selected scope"),
    ("Shared Cost Pool",compact(int(totals.shared_pool_cents)/100,currency),"Signed shared-service costs"),
    ("Shared Distributed",compact(int(totals.shared_distributed_cents)/100,currency),"Modeled allocation · "+method),
    ("Unassigned Ownership",compact(int(totals.unassigned_cents)/100,currency),"Signed net amount without a known owner"),
],comparisons=[
    prior.indicator(totals.source_cents,prior_source,True),
    prior.indicator(totals.shared_pool_cents,prior_pool,True),
    prior.indicator(totals.shared_distributed_cents,prior_distributed,reason=distribution_reason),
    None,
])
s=display_amounts(summary)
s["owner"]=s["unit"].where(s.kind.eq("Business unit"),s.unit+" ["+s.kind+"]")
monthly=display_amounts(detail)
monthly["owner"]=monthly["unit"].where(monthly.kind.eq("Business unit"),monthly.unit+" ["+monthly.kind+"]")
cover.charts(
    px.bar(monthly,x="period",y="total",color="owner",barmode="relative",title="Monthly Allocated Cloud Cost",
        labels={"period":"Billing month","total":f"Net cost ({currency})","owner":"Cost owner"},
        color_discrete_map={owner:COLORS.get(owner,SERIES[i%len(SERIES)]) for i,owner in enumerate(s.owner)}).update_layout(legend=dict(orientation="h",y=-.17)).update_xaxes(title=None),
    distribution_chart(s.owner,s.total,currency,"Cost by Business Unit","Allocated cost"),
    "Modeled showback only. Includes direct, distributed, unassigned and retained shared costs.")
findings=allocation_insights(summary,audit,currency,method)
cover.insights(findings)
st.divider()
st.header("Detailed cost allocation")
a,b,c = st.columns(3)
a.metric("Named business units", len(units))
b.metric("Retained shared cost", money(int(totals.retained_cents)/100, currency))
c.metric("Reconciliation variance", money(int(totals.variance_cents)/100, currency))
if audit.variance_cents.eq(0).all():
    st.success("All observed months reconcile exactly: direct + distributed shared + unassigned + retained shared = source cost.")
if audit.retained_cents.ne(0).any():
    st.warning("At least one month has a shared pool without eligible positive weights. Review retained amounts in the monthly audit.")
if (summary.kind == "Unassigned").any():
    st.warning("Unassigned ownership is excluded from distribution recipients; review business-unit labels before any chargeback.")
st.caption(f"{params[1]} to {params[2]} · {currency} · {basis_label}. Monthly totals cover only selected billing dates; partial months are not extrapolated.")

st.subheader("Allocation by business unit")
s = display_amounts(summary)
s["owner"] = s["unit"].where(s.kind.eq("Business unit"), s.unit+" ["+s.kind+"]")
names = {"direct":"Direct cost","shared":"Distributed shared","unassigned":"Unassigned cost","retained":"Retained shared"}
long = s.rename(columns=names).melt(id_vars=["owner"], value_vars=list(names.values()),
                                    var_name="Component", value_name="Cost")
chart(px.bar(long, x="owner", y="Cost", color="Component", barmode="relative",
             color_discrete_sequence=["#38BDF8","#A78BFA","#FBBF24","#F87171"],
             labels={"owner":"Cost owner","Cost":f"Net cost ({currency})"}), 390)
st.subheader("Shared cost flow")
# Separate credit flows; Plotly Sankey requires positive link magnitudes.
flow_type = st.radio("Flow to display", ["Positive monthly allocations", "Monthly credit allocations"], horizontal=True)
flow = detail.loc[detail.kind.eq("Business unit")].copy()
credit = flow_type == "Monthly credit allocations"
flow = flow.loc[flow.shared_cents.lt(0) if credit else flow.shared_cents.gt(0)]
links = flow.groupby("unit").shared_cents.sum().abs()
if links.empty:
    st.caption("No distributed shared amounts in this flow direction for the selected scope.")
else:
    fig = go.Figure(go.Sankey(node=dict(label=["Shared Services"]+links.index.tolist()),
                              link=dict(source=[0]*len(links), target=list(range(1,len(links)+1)),
                                        value=(links/100).tolist(), label=[currency]*len(links))))
    fig.update_layout(title="Shared credit magnitude" if credit else "Distributed shared charges")
    chart(fig, 340)
    st.caption("Flow uses positive magnitudes of separate signed monthly allocations. Retained shared and unassigned ownership are excluded.")

st.subheader("Showback report")
table = s[["kind","unit","direct","shared","unassigned","retained","total"]].rename(
    columns={"kind":"Owner type","unit":"Owner", **names, "total":"Total cost"})
config = {name:st.column_config.NumberColumn(name,format="%.2f") for name in list(names.values())+["Total cost"]}
st.dataframe(table, hide_index=True, width="stretch", column_config=config)
st.subheader("Monthly reconciliation audit")
st.dataframe(display_amounts(audit), hide_index=True, width="stretch")
st.caption("All amounts are net of credits; a zero net amount does not imply that no individual charges or credits occurred.")
def report(frame):
    return safe_csv(export(frame,currency,method,basis_label,params[1],params[2],params[3:],custom))
a,b,c = st.columns(3)
a.download_button("Export showback summary", report(summary), "allocation_summary.csv", "text/csv")
b.download_button("Export monthly detail", report(detail), "allocation_monthly.csv", "text/csv")
c.download_button("Export reconciliation", report(audit), "allocation_reconciliation.csv", "text/csv")


from common.budget_monitoring import render_budget
render_budget(where, params, rev, currency, basis)

# FinOpsFlow v0.4.8: business insights and reporting
render_insights("Cost Allocation", params, rev, basis_label,
    {"Allocation method": method, "Custom weights": custom,
     "Analysis": "Showback results; separate budget monitoring controls and export"},
    findings,report_container=cover.report_area,kpis=cover.report_kpis)
