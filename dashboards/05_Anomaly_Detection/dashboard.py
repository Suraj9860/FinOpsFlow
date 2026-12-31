from common.export_safety import safe_csv
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from common.sql_analytics import filters, query
from common.presentation import chart, compact, money
from common.anomaly_detection import HISTORY_DAYS, METHODS, detect, report, isolation_forest_status, MLUnavailableError
from common.dashboard_overview import DashboardOverview, flagged_distribution
from common.business_insights import anomaly_insights, render_insights
from common.smart_comparison import prior_period

cover=DashboardOverview()

from common.sql_analytics import provenance
st.info(provenance()+". Statistical and machine-learning flags are investigation candidates, not verified billing errors or savings.")
where, params, rev, currency = filters()
start, end = params[1:3]
a,b = st.columns(2)
basis_label = a.radio("Cost basis", ["Effective cost","Billed cost"],horizontal=True)
basis = {"Effective cost":"EffectiveCost","Billed cost":"BilledCost"}[basis_label]
level = b.selectbox("Analysis scope",["All selected providers","Provider","Service","Resource"])
extra, scope_params = "", ()
scope_label = level
# Explicit allowlist for SQL column names; values always parameterized.
if level != "All selected providers":
    cols = {"Provider":["ProviderName"],"Service":["ProviderName","ServiceName"],
            "Resource":["ProviderName","ResourceId"]}[level]
    keys = ",".join(cols)
    candidates = query(f"SELECT {keys}, sum({basis}) AS total FROM billing"+where+
                       f" AND {' AND '.join(c+' IS NOT NULL' for c in cols)} GROUP BY {keys} ORDER BY total DESC",
                       params, rev)
    if candidates.empty:
        st.warning("No eligible groups in this selection.")
        st.stop()
    options = list(candidates[cols].itertuples(index=False,name=None))
    scope_params = st.selectbox(f"Choose {level.lower()}",options,format_func=lambda x:" / ".join(map(str,x)))
    extra = " AND "+" AND ".join(c+"=?" for c in cols)
    scope_label = " / ".join(map(str,scope_params))
ml_ready, ml_problem = isolation_forest_status()
if not ml_ready:
    st.warning("Isolation Forest and combined detection are unavailable in this Python environment. "
               "Robust statistical detection is still available. No machine-learning predictions are being generated. "
               "Ask the device administrator to review the approved Python and scikit-learn installation.")
    print("FinOpsFlow Isolation Forest unavailable:", ml_problem)
available_methods = METHODS if ml_ready else (METHODS[0],)
with st.expander("Detection policy", expanded=False):
    c1,c2,c3 = st.columns(3)
    method = c1.selectbox("Detection method",available_methods,index=len(available_methods)-1)
    threshold = c2.slider("Robust score threshold",2.0,6.0,3.5,.5,disabled=method==METHODS[1])
    contamination = c3.slider("Isolation Forest sensitivity (%)",1,15,5,1,disabled=method==METHODS[0])/100
    c1,c2 = st.columns(2)
    direction = c1.radio("Review direction",["Increases only","Increases and decreases"])
    minimum = c2.number_input(f"Minimum absolute cost difference ({currency})",min_value=0.0,
                              value=0.0,step=10.0)
    st.caption("Baseline: same weekday over the preceding 56 calendar days (at least 4 observations), otherwise preceding 28 days (at least 14). "
               "Isolation Forest uses only earlier valid features from the prior 90 days, at least 28 rows, and refits every 14 calendar days. "
               "Sensitivity is a training parameter, not a promised alert rate.")
history_start = (pd.Timestamp(start)-pd.Timedelta(days=HISTORY_DAYS)).date()
history_params = (params[0],history_start,end,*params[3:],*scope_params)
daily = query(f"SELECT ChargePeriodStart AS day, sum({basis}) AS cost FROM billing"+where+extra+
              " GROUP BY 1 ORDER BY 1",history_params,rev)
if daily.empty:
    st.warning("No matching billing observations.")
    st.stop()

def screen(frame, method, threshold, contamination, direction, minimum):
    return detect(frame, method, threshold, contamination, direction, minimum)

try:
    with st.spinner("Building historical baselines and screening selected cost series..."):
        scored = screen(daily,method,threshold,contamination,direction,minimum)
except MLUnavailableError:
    st.error("Isolation Forest is unavailable. Select Robust baseline or use an administrator-approved ML environment.")
    st.stop()
except (ValueError, ArithmeticError) as e:
    st.error(str(e))
    st.stop()
d = scored.loc[scored.day.between(pd.Timestamp(start),pd.Timestamp(end))].copy()
if d.empty:
    st.warning("No observations in the selected review period.")
    st.stop()
flagged = d[d.flag].sort_values("day",ascending=False)
eligible = int(d.evaluated.sum())
observed = len(d)
calendar_days = (end-start).days+1
ml_available = int(d.ml_score.notna().sum())
increase = flagged.loc[flagged.delta.gt(0),"delta"].sum()
decrease = abs(float(flagged.loc[flagged.delta.lt(0),"delta"].sum()))
# A provider-specific scope must require coverage only for that provider.
comparison_providers=params[3:] if level=="All selected providers" else (scope_params[0],)
prior=prior_period((where+extra,(*params,*scope_params),rev,currency),query,providers=comparison_providers)
previous_flags=previous_increase=previous_decrease=None
comparison_reason=None
if prior.covered:
    if eligible!=calendar_days:
        comparison_reason="Not every selected calendar day could be evaluated with this policy"
    else:
        pstart,pend=prior.params[1:3]
        prior_history=(prior.params[0],(pd.Timestamp(pstart)-pd.Timedelta(days=HISTORY_DAYS)).date(),pend,*prior.params[3:])
        prev_daily=query(f"SELECT ChargePeriodStart AS day, sum({basis}) AS cost FROM billing"+where+extra+
                         " GROUP BY 1 ORDER BY 1",prior_history,rev)
        try:
            prev_scored=screen(prev_daily,method,threshold,contamination,direction,minimum)
            prev_sel=prev_scored.loc[prev_scored.day.between(pd.Timestamp(pstart),pd.Timestamp(pend))]
            if len(prev_sel)==calendar_days and int(prev_sel.evaluated.sum())==calendar_days:
                pf=prev_sel.loc[prev_sel.flag]
                previous_flags=len(pf)
                previous_increase=pf.loc[pf.delta.gt(0),"delta"].sum()
                previous_decrease=abs(float(pf.loc[pf.delta.lt(0),"delta"].sum()))
            else:
                comparison_reason="Not every prior calendar day could be evaluated with this policy"
        except (MLUnavailableError,ValueError,ArithmeticError):
            comparison_reason="Prior-period screening with the selected policy is unavailable"
cover.cards([
    ("Flagged Days",f"{len(flagged):,}","Days meeting the selected policy"),
    ("Days Evaluated",f"{eligible}/{observed}","Evaluated / observed billing days"),
    ("Upward Difference",compact(increase,currency),"Flagged differences vs modeled baseline"),
    ("Downward Difference",compact(decrease,currency),"Magnitude of downward differences"),
],comparisons=[
    prior.indicator(len(flagged),previous_flags,reason=comparison_reason),
    None,
    prior.indicator(increase,previous_increase,reason=comparison_reason),
    prior.indicator(decrease,previous_decrease,reason=comparison_reason),
])
st.caption(f"{scope_label} · {basis_label} · {observed} observed of {calendar_days} selected calendar days. "
           "Differences versus modeled baseline are not recoverable losses or savings.")
if eligible < observed or (method != METHODS[0] and ml_available < observed):
    st.warning(f"{observed-eligible} observed days could not be evaluated by the selected policy. "
               + (f"Isolation Forest scores available for {ml_available}/{observed} observed days. " if method != METHODS[0] else "")
               + "Missing history or nonconsecutive daily observations are not automatically labeled normal.")
if observed < calendar_days:
    st.info("Missing billing days are not treated as zero, and charts show gaps.")

# Reindex for visualization only, to show missing observations as gaps.
series = d.set_index("day").reindex(pd.date_range(start,end,freq="D")).rename_axis("day").reset_index()
fig = go.Figure()
fig.add_scatter(x=series.day,y=series.cost,mode="lines",name="Observed cost",line=dict(color="#38BDF8"))
fig.add_scatter(x=series.day,y=series.baseline,mode="lines",name="Historical median",line=dict(color="#A78BFA",dash="dash"))
for text,color in [("Increase","#F87171"),("Decrease","#FBBF24")]:
    f = flagged[flagged.direction.eq(text)]
    fig.add_scatter(x=f.day,y=f.cost,mode="markers",name=f"Flagged {text.lower()}",
                    marker=dict(size=10,color=color),customdata=f[["reason","delta"]],
                    hovertemplate="%{x|%Y-%m-%d}<br>Cost: %{y:,.2f}<br>%{customdata[0]}<br>Difference: %{customdata[1]:,.2f}<extra></extra>")
fig.update_layout(title="Daily Cost & Historical Baseline",yaxis_title=f"Net cost ({currency})",legend=dict(orientation="h",y=-.22,x=0))
cover.charts(fig,flagged_distribution(flagged),"Missing days stay as gaps. Flags are investigation candidates, not verified errors or savings.")
findings=anomaly_insights(d,flagged,calendar_days,currency,method)
cover.insights(findings)
st.divider()
st.header("Detailed anomaly investigation")
if method != METHODS[1]:
    fig = px.line(series,x="day",y="robust_score",title="Robust deviation from baseline",
                  labels={"day":"Billing day","robust_score":"Signed robust score"})
    fig.add_hline(y=threshold,line_dash="dash",line_color="#F87171")
    if direction=="Increases and decreases":
        fig.add_hline(y=-threshold,line_dash="dash",line_color="#FBBF24")
    chart(fig,290)
if method != METHODS[0]:
    fig = px.line(series,x="day",y="ml_score",title="Isolation Forest decision scores",
                  labels={"day":"Billing day","ml_score":"Decision score"})
    fig.add_hline(y=0,line_dash="dash",line_color="#F87171")
    chart(fig,290)
    st.caption("Negative decision scores indicate model outliers; they are not probabilities. The direction and minimum difference filters determine which outliers enter the review queue.")

st.subheader("Investigation queue")
if flagged.empty:
    st.success("No days meet the selected review policy. This does not establish that billing is error-free.")
else:
    fields = ["day","severity","direction","reason","cost","baseline","delta","robust_score","ml_score","ml_training_through"]
    view = flagged[fields].copy()
    st.dataframe(view, hide_index=True,width="stretch",
                 column_config={k:st.column_config.NumberColumn(k.replace("_"," ").title(),format="%.2f") for k in ["cost","baseline","delta","robust_score","ml_score"]})
    st.subheader("Inspect flagged day")
    chosen = st.selectbox("Date to investigate",flagged.day.dt.date.tolist(),format_func=lambda value:value.isoformat())
    sel = flagged.loc[flagged.day.dt.date.eq(chosen)].iloc[0]
    a,b,c = st.columns(3)
    a.metric("Observed",money(sel.cost,currency))
    b.metric("Historical baseline",money(sel.baseline,currency))
    c.metric("Signed difference",money(sel.delta,currency))
    # Describe composition of actual cost that day, not causal attribution.
    dims = "ProviderName, ServiceName" if level=="Resource" else "ProviderName, ServiceName, ResourceId"
    day_params = (params[0],chosen,chosen,*params[3:],*scope_params)
    group = query(f"SELECT {dims}, sum({basis}) AS cost, count(*) AS charge_rows FROM billing"+where+extra+
                  f" GROUP BY {dims} ORDER BY abs(sum({basis})) DESC LIMIT 15",day_params,rev)
    if not group.empty:
        group["component"] = group[dims.split(", ")].astype(str).agg(" / ".join,axis=1)
        fig = px.bar(group.sort_values("cost"),x="cost",y="component",orientation="h",
                     labels={"cost":f"Observed net cost ({currency})","component":"Billing component"},
                     title="Top 15 components by absolute observed net cost")
        chart(fig,430)
        st.dataframe(group.drop(columns="component"),hide_index=True,width="stretch")
    st.caption("These components show cost composition on the flagged day. They do not establish which component caused the deviation. Compare usage, deployments, pricing and credits with source records.")

st.subheader("Export review evidence")
def csv(frame):
    return safe_csv(report(frame,currency,scope_label,basis_label,method,threshold,contamination,direction,minimum,start,end,params[3:]).assign(data_provenance=provenance()))
a,b = st.columns(2)
a.download_button("Export flagged days",csv(flagged),"anomaly_review.csv","text/csv")
b.download_button("Export daily scoring audit",csv(d),"anomaly_daily_audit.csv","text/csv")
st.info("Batch investigation is enabled; automated webhook delivery and live provider ingestion remain future work.")

# FinOpsFlow v0.4.8: business insights and reporting
render_insights("Anomaly Detection", params, rev, basis_label,
    {"Analysis scope": scope_label, "Scope level": level, "Method": method,
     "Robust threshold": threshold, "Isolation Forest training sensitivity": contamination,
     "Review direction": direction, "Minimum absolute difference": minimum,
     "Observed days": observed, "Evaluated days": eligible},
    findings,report_container=cover.report_area,kpis=cover.report_kpis,
    full_scope=level=="All selected providers",scope_reason="Anomaly review is limited to "+str(scope_label))
