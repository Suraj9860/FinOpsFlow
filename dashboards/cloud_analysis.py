import pandas as pd
import plotly.express as px
import streamlit as st

from dashboards.billing_common import (
    add_monthly_line,
    filter_billing,
    load_billing,
    monthly_cost,
    render_filter_sidebar,
    service_cost_breakdown,
)
from utils.theme import LIGHT_CHART_COLORS, apply_dashboard_theme, style_dashboard_plotly_chart, style_section_header


def _bar(frame: pd.DataFrame, x: str, y: str, title: str, horizontal: bool = False) -> None:
    style_section_header(title)
    if frame.empty:
        st.info("No records match the selected filters.")
        return
    fig = px.bar(
        frame, x=x if not horizontal else y, y=y if not horizontal else x,
        orientation="h" if horizontal else "v",
        color_discrete_sequence=[LIGHT_CHART_COLORS[0]],
    )
    labels = {
        "ProviderName": "Cloud Provider",
        "RegionName": "Region",
        "ServiceName": "Service",
        "ChargeCategory": "Charge Category",
        "EffectiveCost": "Effective Cost (USD)",
    }
    fig.update_layout(
        showlegend=False,
        xaxis_title=labels[y] if horizontal else labels[x],
        yaxis_title=labels[x] if horizontal else labels[y],
    )
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    fig.update_xaxes(tickprefix="$", separatethousands=True)
    fig.update_traces(
        hovertemplate=("<b>%{y}</b><br>$%{x:,.2f}<extra></extra>" if horizontal
                       else "<b>%{x}</b><br>$%{y:,.2f}<extra></extra>")
    )
    st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")


def render() -> None:
    apply_dashboard_theme()
    frame = load_billing()
    st.caption("FINOPS ANALYTICS")
    st.title("Cloud Cost Analysis")
    st.write("Compare effective cost across providers, regions, services, and charge types.")

    with st.container(border=True):
        style_section_header("FILTERS")
        date_range, providers, regions, services, units, categories = render_filter_sidebar(frame, "cloud")
    filtered = filter_billing(frame, date_range, providers, regions, services, units, categories)

    columns = st.columns(4)
    columns[0].metric("Effective cost", "${:,.2f}".format(filtered["EffectiveCost"].sum()) if not filtered.empty else "$0.00")
    columns[1].metric("Billed cost", "${:,.2f}".format(filtered["BilledCost"].sum()) if not filtered.empty else "$0.00")
    columns[2].metric("Active resources", int(filtered["ResourceId"].nunique()) if not filtered.empty else 0)
    columns[3].metric("Services", int(filtered["ServiceName"].nunique()) if not filtered.empty else 0)

    add_monthly_line(monthly_cost(filtered), "Monthly Cost Trends")

    left, right = st.columns(2)
    with left:
        by_provider = (
            filtered.groupby("ProviderName", as_index=False)["EffectiveCost"].sum()
            .sort_values("EffectiveCost", ascending=False)
            if not filtered.empty else pd.DataFrame(columns=["ProviderName", "EffectiveCost"])
        )
        _bar(by_provider, "ProviderName", "EffectiveCost", "Cost by Cloud Provider")
    with right:
        by_region = (
            filtered.groupby("RegionName", as_index=False)["EffectiveCost"].sum()
            .sort_values("EffectiveCost", ascending=False)
            if not filtered.empty else pd.DataFrame(columns=["RegionName", "EffectiveCost"])
        )
        _bar(by_region, "RegionName", "EffectiveCost", "Cost by Region")

    left, right = st.columns(2)
    with left:
        by_service = service_cost_breakdown(filtered)
        _bar(by_service, "ServiceName", "EffectiveCost", "Top Services", horizontal=True)
    with right:
        by_charge = (
            filtered.groupby("ChargeCategory", as_index=False)["EffectiveCost"].sum()
            .sort_values("EffectiveCost", ascending=False)
            if not filtered.empty else pd.DataFrame(columns=["ChargeCategory", "EffectiveCost"])
        )
        _bar(by_charge, "ChargeCategory", "EffectiveCost", "Cost by Charge Category")

    style_section_header("Service Cost Breakdown")
    if by_service.empty:
        st.info("No service costs match the selected filters.")
    else:
        service_detail = by_service.rename(
            columns={
                "ServiceName": "Service",
                "EffectiveCost": "Effective cost",
                "Resources": "Resources",
                "Records": "Charge records",
                "Share": "Cost share",
                "CostPerResource": "Cost per resource",
                "CostPerRecord": "Cost per charge record",
            }
        ).copy()
        for column in ("Effective cost", "Cost per resource", "Cost per charge record"):
            service_detail[column] = service_detail[column].map(
                lambda value: "${:,.4f}".format(value)
            )
        service_detail["Cost share"] = service_detail["Cost share"].map(
            lambda value: "{:.1%}".format(value)
        )
        st.dataframe(service_detail, width="stretch", hide_index=True)
