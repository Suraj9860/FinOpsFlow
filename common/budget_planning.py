"""Budget planning section for Executive Overview; reuses its filtered warehouse."""
from common.export_safety import safe_csv
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common.budget_forecast import complete_months, latest_consecutive, forecast, backtest, budget_rows
from common.sql_analytics import query
from common.presentation import money, chart


def render_budget_planning(ctx):
    where, params, rev, currency = ctx
    start, end = params[1:3]
    st.subheader("Budget planning & cost forecast")
    st.caption("Scenario planning on selected billing. Projections are not live forecasts or approved budgets.")
    method_label = st.radio("Cost basis", ["Effective cost", "Billed cost"], horizontal=True, key="budget045_basis")
    cost_field = "EffectiveCost" if method_label == "Effective cost" else "BilledCost"
    daily = query(
        f"SELECT CAST(ChargePeriodStart AS DATE) AS day, SUM({cost_field}) AS cost "
        "FROM billing" + where + " GROUP BY 1 ORDER BY 1", params, rev)
    try:
        if daily.empty:
            st.info("No billing data for this selection.")
            return
        months = complete_months(
            [(pd.Timestamp(d).date(), c) for d, c in daily[["day","cost"]].itertuples(index=False, name=None)],
            start, end)
    except (ValueError, ArithmeticError, TypeError):
        st.error("Daily billing totals could not be validated for planning.")
        return
    tail = latest_consecutive(months)
    if len(tail) < 3:
        st.info("Select at least three consecutive fully observed calendar months to generate a forecast.")
        return
    st.caption(f"Training window ends {tail[-1][0]:%B %Y}. Only months with a billing observation "
               "on every calendar day qualify; incomplete months and earlier gaps are excluded. "
               "Daily observation coverage does not prove invoice completeness. Predictions start "
               "after the last complete month and may overlap a selected partial month.")
    c1, c2 = st.columns(2)
    options = ["3-month moving average"] + (["6-month linear trend"] if len(tail)>=6 else [])
    model_label = c1.selectbox("Forecast method", options, key="budget045_method")
    method = "average" if model_label.startswith("3") else "trend"
    horizon = c2.selectbox("Forecast horizon (months)", [1, 2, 3, 4, 5, 6], index=2, key="budget045_horizon")
    adjustment = st.slider("Scenario adjustment (%)", -50, 50, 0, 5, key="budget045_adjustment",
                           help="Changes the model projection by a fixed percentage; not a verified saving.")
    base = forecast(tail, horizon=horizon, method=method, adjustment=adjustment)
    # Defaults to recent positive average, or one unit if net historical credits dominate.
    suggested = max(1.0, float(sum(v for _, v in tail[-3:])/3))
    budget = st.number_input(f"Monthly budget ({currency})", min_value=0.01,
                             value=round(suggested,2), step=100.0, format="%.2f",
                             key="budget045_amount_"+str(currency)+"_"+cost_field)
    result = budget_rows(base, budget)
    total = sum(r[1] for r in result)
    budget_total = sum(r[2] for r in result)
    variance = sum(r[3] for r in result)
    a,b,c = st.columns(3)
    a.metric("Projected total", money(total, currency))
    b.metric("Total planning budget", money(budget_total, currency))
    c.metric("Projected variance", money(variance, currency),
             help="Projection minus budget. Positive is over budget.")
    over = sum(r[4] == "Over budget" for r in result)
    if over:
        st.warning(f"{over} of {len(result)} projected months exceed your budget. Review the forecast inputs and cost drivers.")
    else:
        st.success("No projected month exceeds the selected budget under this scenario.")
    if any(r[1] < 0 for r in result):
        st.warning("A signed net-cost forecast is negative. Credits or trend extrapolation may explain it; review before using it for planning.")
    mae, count = backtest(tail, method)
    if count:
        st.caption(f"Historical one-month-ahead mean absolute error: {money(mae,currency)} "
                   f"across {count} rolling comparisons (unadjusted model). Not a confidence interval.")
    else:
        st.caption("Not enough earlier complete months to estimate historical one-month-ahead error.")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[m for m,_ in tail[-12:]], y=[float(v) for _,v in tail[-12:]],
                             name="Observed complete months", mode="lines+markers",
                             line=dict(color="#38BDF8", width=3)))
    fig.add_trace(go.Scatter(x=[r[0] for r in result], y=[float(r[1]) for r in result],
                             name="Projected cost", mode="lines+markers",
                             line=dict(color="#A78BFA", dash="dash", width=3)))
    fig.add_trace(go.Scatter(x=[r[0] for r in result], y=[float(r[2]) for r in result],
                             name="Planning budget", mode="lines+markers",
                             line=dict(color="#FBBF24", dash="dot")))
    fig.update_layout(title="Historical cost and budget forecast", xaxis_title="Billing month",
                      yaxis_title=f"Net cost ({currency})", hovermode="x unified")
    chart(fig, 390)
    out = pd.DataFrame(result, columns=["month","projected_cost","monthly_budget","variance","status"])
    out["month"] = out["month"].astype(str)
    out["currency"] = currency
    out["cost_basis"] = method_label
    out["method"] = model_label
    out["scenario_adjustment_pct"] = adjustment
    out["history_through"] = tail[-1][0].strftime("%Y-%m")
    out["provider_scope"] = ", ".join(map(str, params[3:]))
    st.dataframe(out[["month","projected_cost","monthly_budget","variance","status"]], hide_index=True, width="stretch")
    st.download_button("Export budget forecast", safe_csv(out),
                       "finopsflow_budget_forecast.csv", "text/csv", key="budget045_export")
