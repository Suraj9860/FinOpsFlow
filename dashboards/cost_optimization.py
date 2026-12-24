import pandas as pd
import plotly.express as px
import streamlit as st

from dashboards.billing_common import filter_billing, load_billing, render_filter_sidebar
from utils.theme import LIGHT_CHART_COLORS, apply_dashboard_theme, style_dashboard_plotly_chart, style_section_header


def render() -> None:
    apply_dashboard_theme()
    frame = load_billing()
    st.caption("FINOPS ANALYTICS")
    st.title("Cost Optimization")
    st.write("Surface the largest drivers and credit opportunities in the billing data.")

    with st.container(border=True):
        style_section_header("FILTERS")
        date_range, providers, regions, services, units, categories = render_filter_sidebar(frame, "optimization")
    filtered = filter_billing(frame, date_range, providers, regions, services, units, categories)
    if filtered.empty:
        st.info("No records match the selected filters.")
        st.stop()

    billed = float(filtered["BilledCost"].sum())
    effective = float(filtered["EffectiveCost"].sum())
    credits = billed - effective

    columns = st.columns(4)
    columns[0].metric("Billed cost", "${:,.2f}".format(billed))
    columns[1].metric("Effective cost", "${:,.2f}".format(effective))
    columns[2].metric("Recorded savings", "${:,.2f}".format(credits))
    columns[3].metric("Savings rate",
                     "{:.2%}".format(credits / billed) if billed else "0.00%",
                     help="(Billed cost - Effective cost) / Billed cost")

    left, right = st.columns(2)
    with left:
        style_section_header("Top Services by Effective Cost")
        services = (
            filtered.groupby("ServiceName", as_index=False)["EffectiveCost"].sum()
            .sort_values("EffectiveCost", ascending=False)
            .head(15)
        )
        fig = px.bar(services, x="EffectiveCost", y="ServiceName", orientation="h",
                     color_discrete_sequence=[LIGHT_CHART_COLORS[0]])
        fig.update_layout(yaxis={"categoryorder": "total ascending"},
                          xaxis_title="Effective cost (USD)", yaxis_title="Service")
        fig.update_xaxes(tickprefix="$", separatethousands=True)
        fig.update_traces(hovertemplate="<b>%{y}</b><br>$%{x:,.2f}<extra></extra>")
        st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")

    with right:
        style_section_header("Top Resources by Effective Cost")
        resources = (
            filtered.groupby("ResourceId", as_index=False)["EffectiveCost"].sum()
            .sort_values("EffectiveCost", ascending=False)
            .head(15)
        )
        fig = px.bar(resources, x="EffectiveCost", y="ResourceId", orientation="h",
                     color_discrete_sequence=[LIGHT_CHART_COLORS[1]])
        fig.update_layout(yaxis={"categoryorder": "total ascending"},
                          xaxis_title="Effective cost (USD)", yaxis_title="Resource")
        fig.update_xaxes(tickprefix="$", separatethousands=True)
        fig.update_traces(hovertemplate="<b>%{y}</b><br>$%{x:,.2f}<extra></extra>")
        st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")

    style_section_header("Optimization Candidate Detail")
    candidate = (
        filtered.groupby(["ResourceId", "ProviderName", "ServiceName", "RegionName", "BusinessUnit"], as_index=False)
        .agg(
            BilledCost=("BilledCost", "sum"),
            EffectiveCost=("EffectiveCost", "sum"),
            ChargeRecords=("ResourceId", "size"),
        )
    )
    candidate["RecordedSavings"] = candidate["BilledCost"] - candidate["EffectiveCost"]
    candidate = candidate.sort_values(["EffectiveCost", "RecordedSavings"], ascending=False).head(100)
    display = candidate.rename(columns={
        "RecordedSavings": "Recorded Savings",
        "ChargeRecords": "Charge Records",
    })
    for column in ("BilledCost", "EffectiveCost", "Recorded Savings"):
        display[column] = display[column].map(lambda value: "${:,.2f}".format(value))
    st.dataframe(display, width="stretch", hide_index=True)
