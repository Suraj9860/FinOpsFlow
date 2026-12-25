import pandas as pd
import plotly.express as px
import streamlit as st

from dashboards.billing_common import (
    filter_billing,
    load_billing,
    render_filter_sidebar,
    service_cost_breakdown,
)
from utils.theme import LIGHT_CHART_COLORS, apply_dashboard_theme, style_dashboard_plotly_chart, style_section_header


def render() -> None:
    apply_dashboard_theme()
    frame = load_billing()
    st.caption("FINOPS ANALYTICS")
    st.title("Unit Economics")
    st.write("Measure effective cloud cost per resource and per billable charge record.")

    with st.container(border=True):
        style_section_header("FILTERS")
        date_range, providers, regions, services, units, categories = render_filter_sidebar(frame, "unit")
    filtered = filter_billing(frame, date_range, providers, regions, services, units, categories)

    effective = float(filtered["EffectiveCost"].sum()) if not filtered.empty else 0.0
    resources = int(filtered["ResourceId"].nunique()) if not filtered.empty else 0
    records = len(filtered)
    cost_per_resource = effective / resources if resources else 0.0
    cost_per_record = effective / records if records else 0.0

    columns = st.columns(5)
    columns[0].metric("Effective cost", "${:,.2f}".format(effective))
    columns[1].metric("Billable records", f"{records:,}")
    columns[2].metric("Active resources", f"{resources:,}")
    columns[3].metric("Cost per resource", "${:,.2f}".format(cost_per_resource))
    columns[4].metric("Cost per charge record", "${:,.4f}".format(cost_per_record))

    style_section_header("Monthly Cost Efficiency")
    if filtered.empty:
        st.info("No records match the selected filters.")
    else:
        monthly = filtered.copy()
        monthly["Month"] = monthly["ChargePeriodStart"].dt.to_period("M").dt.to_timestamp()
        monthly = (
            monthly.groupby("Month", as_index=False)
            .agg(
                EffectiveCost=("EffectiveCost", "sum"),
                Resources=("ResourceId", "nunique"),
                Records=("ResourceId", "size"),
            )
        )
        monthly["Cost per resource"] = monthly["EffectiveCost"] / monthly["Resources"]
        monthly["Cost per charge record"] = monthly["EffectiveCost"] / monthly["Records"]
        fig = px.line(
            monthly,
            x="Month",
            y=["Cost per resource", "Cost per charge record"],
            markers=True,
            color_discrete_sequence=LIGHT_CHART_COLORS,
        )
        fig.update_layout(
            xaxis_title="Month",
            yaxis_title="USD",
            hovermode="x unified",
            legend_title_text="",
        )
        fig.update_xaxes(tickformat="%b %Y")
        fig.update_yaxes(tickprefix="$", separatethousands=True)
        fig.update_traces(hovertemplate="%{x|%B %Y}<br>%{fullData.name}: $%{y:,.4f}<extra></extra>")
        st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")

    left, right = st.columns(2)
    with left:
        style_section_header("Cost per Resource by Business Unit")
        efficiency = (
            filtered.groupby("BusinessUnit", as_index=False)
            .agg(EffectiveCost=("EffectiveCost", "sum"), Resources=("ResourceId", "nunique"))
            if not filtered.empty else pd.DataFrame(columns=["BusinessUnit", "EffectiveCost", "Resources"])
        )
        if not efficiency.empty:
            efficiency["Cost per resource"] = efficiency["EffectiveCost"] / efficiency["Resources"]
            efficiency = efficiency.sort_values("Cost per resource", ascending=False)
            fig = px.bar(efficiency, x="BusinessUnit", y="Cost per resource",
                         color_discrete_sequence=[LIGHT_CHART_COLORS[1]])
            fig.update_layout(showlegend=False, xaxis_title="Business unit",
                              yaxis_title="Cost per resource (USD)")
            fig.update_yaxes(tickprefix="$", separatethousands=True)
            fig.update_traces(hovertemplate="<b>%{x}</b><br>$%{y:,.2f}<extra></extra>")
            st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")
        else:
            st.info("No unit efficiency data matches the selected filters.")
    with right:
        style_section_header("Monthly Unit Economics")
        if filtered.empty:
            st.info("No monthly data matches the selected filters.")
        else:
            st.dataframe(monthly.sort_values("Month", ascending=False),
                         width="stretch", hide_index=True)

    style_section_header("Service Unit Economics")
    service_economics = service_cost_breakdown(filtered)
    if service_economics.empty:
        st.info("No service unit economics match the selected filters.")
        return

    left, right = st.columns(2)
    with left:
        chart_data = service_economics.sort_values("CostPerResource", ascending=False)
        fig = px.bar(
            chart_data,
            x="ServiceName",
            y="CostPerResource",
            color_discrete_sequence=[LIGHT_CHART_COLORS[2]],
        )
        fig.update_layout(
            showlegend=False,
            xaxis_title="Service",
            yaxis_title="Cost per resource (USD)",
        )
        fig.update_yaxes(tickprefix="$", separatethousands=True)
        fig.update_traces(
            hovertemplate="<b>%{x}</b><br>$%{y:,.2f} per resource<extra></extra>"
        )
        st.plotly_chart(style_dashboard_plotly_chart(fig), width="stretch")
    with right:
        detail = service_economics.rename(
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
            detail[column] = detail[column].map(lambda value: "${:,.4f}".format(value))
        detail["Cost share"] = detail["Cost share"].map(lambda value: "{:.1%}".format(value))
        st.dataframe(detail, width="stretch", hide_index=True)
