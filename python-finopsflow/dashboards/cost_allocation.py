import pandas as pd
import plotly.express as px
import streamlit as st

from dashboards.billing_common import filter_billing, load_billing, render_filter_sidebar
from utils.theme import LIGHT_CHART_COLORS, apply_dashboard_theme, style_dashboard_plotly_chart, style_section_header


def render() -> None:
    apply_dashboard_theme()
    frame = load_billing()
    st.caption("FINOPS ANALYTICS")
    st.title("Cost Allocation")
    st.write("Allocate effective cost across business units, providers, regions, services, and resources.")

    with st.container(border=True):
        style_section_header("FILTERS")
        date_range, providers, regions, services, units, categories = render_filter_sidebar(frame, "allocation")
    filtered = filter_billing(frame, date_range, providers, regions, services, units, categories)
    total = float(filtered["EffectiveCost"].sum()) if not filtered.empty else 0.0

    columns = st.columns(5)
    columns[0].metric("Effective cost", "${:,.2f}".format(total))
    columns[1].metric("Business units", int(filtered["BusinessUnit"].nunique()) if not filtered.empty else 0)
    columns[2].metric("Providers", int(filtered["ProviderName"].nunique()) if not filtered.empty else 0)
    columns[3].metric("Regions", int(filtered["RegionName"].nunique()) if not filtered.empty else 0)
    columns[4].metric("Resources", int(filtered["ResourceId"].nunique()) if not filtered.empty else 0)

    left, right = st.columns(2)
    with left:
        style_section_header("Business Unit Allocation")
        table = (
            filtered.groupby("BusinessUnit", as_index=False)["EffectiveCost"].sum()
            .sort_values("EffectiveCost", ascending=False)
            if not filtered.empty else pd.DataFrame(columns=["BusinessUnit", "EffectiveCost"])
        )
        if table.empty:
            st.info("No allocation data matches the selected filters.")
        else:
            table["Share"] = table["EffectiveCost"] / total
            fig = px.pie(table, names="BusinessUnit", values="EffectiveCost", hole=0.58,
                         color_discrete_sequence=LIGHT_CHART_COLORS)
            fig.update_traces(
                textposition="inside",
                textinfo="label+percent",
                hovertemplate="<b>%{label}</b><br>$%{value:,.2f}<br>%{percent}<extra></extra>",
            )
            st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")
    with right:
        style_section_header("Provider Allocation")
        provider = (
            filtered.groupby("ProviderName", as_index=False)["EffectiveCost"].sum()
            .sort_values("EffectiveCost", ascending=False)
            if not filtered.empty else pd.DataFrame(columns=["ProviderName", "EffectiveCost"])
        )
        if provider.empty:
            st.info("No provider allocation matches the selected filters.")
        else:
            fig = px.bar(provider, x="ProviderName", y="EffectiveCost",
                         color="ProviderName", color_discrete_sequence=LIGHT_CHART_COLORS)
            fig.update_layout(showlegend=False, xaxis_title="Cloud Provider",
                              yaxis_title="Effective Cost (USD)")
            fig.update_yaxes(tickprefix="$", separatethousands=True)
            fig.update_traces(hovertemplate="<b>%{x}</b><br>$%{y:,.2f}<extra></extra>")
            st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")

    style_section_header("Allocation Detail")
    detail = (
        filtered.groupby(["BusinessUnit", "ProviderName", "RegionName", "ServiceName"], as_index=False)
        .agg(EffectiveCost=("EffectiveCost", "sum"), Resources=("ResourceId", "nunique"), Records=("ResourceId", "size"))
        if not filtered.empty else pd.DataFrame(columns=[
            "BusinessUnit", "ProviderName", "RegionName", "ServiceName",
            "EffectiveCost", "Resources", "Records",
        ])
    )
    if detail.empty:
        st.info("No allocation details match the selected filters.")
    else:
        detail = detail.sort_values("EffectiveCost", ascending=False)
        detail["Allocation share"] = (detail["EffectiveCost"] / total).map(lambda value: "{:.2%}".format(value))
        detail["EffectiveCost"] = detail["EffectiveCost"].map(lambda value: "${:,.2f}".format(value))
        st.dataframe(detail, width="stretch", hide_index=True)
