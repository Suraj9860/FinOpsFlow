import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from dashboards.billing_common import filter_billing, load_billing, render_filter_sidebar
from utils.theme import LIGHT_CHART_COLORS, apply_dashboard_theme, style_dashboard_plotly_chart, style_section_header


def render() -> None:
    apply_dashboard_theme()
    frame = load_billing()
    st.caption("FINOPS ANALYTICS")
    st.title("Anomaly Detection")
    st.write("Identify unusual daily effective-cost movements using a rolling Z-score.")

    with st.container(border=True):
        style_section_header("FILTERS")
        date_range, providers, regions, services, units, categories = render_filter_sidebar(frame, "anomaly")
    filtered = filter_billing(frame, date_range, providers, regions, services, units, categories)

    if filtered.empty:
        st.info("No records match the selected filters.")
        st.stop()

    daily = (
        filtered.groupby("ChargePeriodStart", as_index=False)["EffectiveCost"]
        .sum()
        .sort_values("ChargePeriodStart")
    )
    daily["RollingMean"] = daily["EffectiveCost"].rolling(14, min_periods=7).mean()
    daily["RollingStd"] = daily["EffectiveCost"].rolling(14, min_periods=7).std()
    daily["ZScore"] = (
        (daily["EffectiveCost"] - daily["RollingMean"]) /
        daily["RollingStd"].replace(0, np.nan)
    )
    anomalies = daily[daily["ZScore"].abs() >= 2].copy()

    columns = st.columns(3)
    columns[0].metric("Observed days", len(daily))
    columns[1].metric("Anomaly days", len(anomalies))
    columns[2].metric("Highest Z-score",
                     "{:.2f}".format(daily["ZScore"].abs().max()) if daily["ZScore"].notna().any() else "N/A")

    style_section_header("Daily Effective Cost")
    fig = px.line(daily, x="ChargePeriodStart", y="EffectiveCost", markers=True,
                  color_discrete_sequence=[LIGHT_CHART_COLORS[0]])
    fig.update_layout(xaxis_title="Date", yaxis_title="Effective cost (USD)", hovermode="x unified")
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    fig.update_traces(hovertemplate="%{x|%b %d, %Y}<br>$%{y:,.2f}<extra></extra>")
    if not anomalies.empty:
        fig.add_scatter(
            x=anomalies["ChargePeriodStart"],
            y=anomalies["EffectiveCost"],
            mode="markers",
            marker={"size": 11, "color": "#EF4444", "line": {"width": 1, "color": "#FFFFFF"}},
            name="Anomaly",
            hovertemplate="%{x|%b %d, %Y}<br>$%{y:,.2f}<extra></extra>",
        )
    st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")

    style_section_header("Detected Anomalies")
    if anomalies.empty:
        st.info("No days exceeded the absolute Z-score threshold of 2.")
    else:
        result = anomalies[["ChargePeriodStart", "EffectiveCost", "RollingMean", "ZScore"]].copy()
        result["EffectiveCost"] = result["EffectiveCost"].map(lambda value: "${:,.2f}".format(value))
        result["RollingMean"] = result["RollingMean"].map(lambda value: "${:,.2f}".format(value))
        result["ZScore"] = result["ZScore"].map(lambda value: "{:.2f}".format(value))
        st.dataframe(result.sort_values("ZScore", ascending=False),
                     width="stretch", hide_index=True)
