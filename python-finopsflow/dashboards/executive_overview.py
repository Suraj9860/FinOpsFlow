import pandas as pd
import plotly.express as px
import streamlit as st

from dashboards.billing_common import (
    add_monthly_line,
    filter_billing,
    load_billing,
    monthly_cost,
    render_filter_sidebar,
)
from utils.theme import (
    LIGHT_CHART_COLORS,
    apply_dashboard_theme,
    style_dashboard_plotly_chart,
    style_section_header,
)


def render() -> None:
    apply_dashboard_theme()
    frame = load_billing()
    st.caption("FINOPS ANALYTICS")
    st.title("Executive Overview")
    st.write("Portfolio-wide cloud cost, savings, usage, and allocation summary.")

    with st.container(border=True):
        style_section_header("FILTERS")
        date_range, providers, regions, services, units, categories = render_filter_sidebar(
            frame, "overview"
        )

    filtered = filter_billing(
        frame, date_range, providers, regions, services, units, categories
    )
    effective = float(filtered["EffectiveCost"].sum()) if not filtered.empty else 0.0
    billed = float(filtered["BilledCost"].sum()) if not filtered.empty else 0.0
    savings = billed - effective

    with st.container(key="finops-kpis"):
        columns = st.columns(5, gap="small")
        columns[0].metric("Effective cost", "${:,.2f}".format(effective))
        columns[1].metric("Billed cost", "${:,.2f}".format(billed))
        columns[2].metric("Net savings / credits", "${:,.2f}".format(savings),
                         delta="Effective below billed" if savings >= 0 else "Effective above billed",
                         delta_color="normal")
        columns[3].metric("Resources", int(filtered["ResourceId"].nunique()) if not filtered.empty else 0)
        columns[4].metric("Charge records", len(filtered))

    monthly = monthly_cost(filtered)
    add_monthly_line(monthly, "Monthly Spend")

    left, right = st.columns(2)
    with left:
        style_section_header("Spend by Provider")
        provider = (
            filtered.groupby("ProviderName", as_index=False)["EffectiveCost"].sum()
            .sort_values("EffectiveCost", ascending=False)
            if not filtered.empty else pd.DataFrame(columns=["ProviderName", "EffectiveCost"])
        )
        if provider.empty:
            st.info("No provider spend matches the selected filters.")
        else:
            fig = px.bar(provider, x="ProviderName", y="EffectiveCost",
                         color="ProviderName", color_discrete_sequence=LIGHT_CHART_COLORS)
            fig.update_layout(showlegend=False, xaxis_title="Cloud Provider",
                              yaxis_title="Effective cost (USD)")
            fig.update_yaxes(tickprefix="$", separatethousands=True)
            fig.update_traces(hovertemplate="<b>%{x}</b><br>$%{y:,.2f}<extra></extra>")
            st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")

    with right:
        style_section_header("Spend by Business Unit")
        unit = (
            filtered.groupby("BusinessUnit", as_index=False)["EffectiveCost"].sum()
            .sort_values("EffectiveCost", ascending=False)
            if not filtered.empty else pd.DataFrame(columns=["BusinessUnit", "EffectiveCost"])
        )
        if unit.empty:
            st.info("No business-unit spend matches the selected filters.")
        else:
            fig = px.bar(unit, x="EffectiveCost", y="BusinessUnit", orientation="h",
                         color_discrete_sequence=[LIGHT_CHART_COLORS[0]])
            fig.update_layout(yaxis={"categoryorder": "total ascending"},
                              xaxis_title="Effective cost (USD)",
                              yaxis_title="Business unit")
            fig.update_xaxes(tickprefix="$", separatethousands=True)
            fig.update_traces(hovertemplate="<b>%{y}</b><br>$%{x:,.2f}<extra></extra>")
            st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")

    style_section_header("Filtered Billing Records")
    if filtered.empty:
        st.info("No billing records match the selected filters.")
    else:
        st.dataframe(filtered.sort_values("EffectiveCost", ascending=False).head(500),
                     width="stretch", hide_index=True)
