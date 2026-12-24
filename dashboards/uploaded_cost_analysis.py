"""Analyze cloud costs uploaded through the data-ingestion dashboard."""

import pandas as pd
import plotly.express as px
import streamlit as st

import database
from utils.calculations import (
    aggregate_costs_by_category,
    aggregate_monthly_costs,
    validate_cost_reconciliation,
)
from utils.theme import (
    LIGHT_CHART_COLORS,
    apply_dashboard_theme,
    style_dashboard_plotly_chart,
    style_section_header,
)


def _render_cost_bar(frame: pd.DataFrame, category: str, title: str) -> None:
    style_section_header(title)
    if frame.empty:
        st.info("No cloud-cost records are available for this breakdown.")
        return

    figure = px.bar(
        frame,
        x="total_cloud_cost_usd",
        y=category,
        orientation="h",
        color_discrete_sequence=[LIGHT_CHART_COLORS[0]],
    )
    figure.update_layout(
        xaxis_title="Cloud Cost (USD)",
        yaxis_title=category.replace("_", " ").title(),
        showlegend=False,
    )
    figure.update_xaxes(tickprefix="$", separatethousands=True)
    figure.update_traces(
        hovertemplate="<b>%{y}</b><br>$%{x:,.2f}<extra></extra>"
    )
    st.plotly_chart(style_dashboard_plotly_chart(figure), width="stretch")


def render() -> None:
    """Render totals and cost breakdowns for the uploaded cloud-cost dataset."""
    apply_dashboard_theme()
    st.caption("FINOPS ANALYTICS")
    st.title("Uploaded Cost Analysis")
    st.write(
        "Review total spend, monthly trends, and the largest cloud-cost "
        "contributors from the uploaded dataset."
    )

    tables = database.query_data(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'main'
        """
    )["table_name"]
    if "cloud_costs" not in set(tables):
        st.info("Upload and load a cloud-cost CSV from Cloud Cost Data Ingestion first.")
        return

    cloud_costs = database.get_cloud_costs()
    if cloud_costs.empty:
        st.info("No cloud-cost records are loaded. Upload a CSV to get started.")
        return

    total_cost = float(cloud_costs["cost_usd"].sum())
    by_provider = aggregate_costs_by_category(cloud_costs, "cloud_provider")
    by_service = aggregate_costs_by_category(cloud_costs, "service")
    by_project = aggregate_costs_by_category(cloud_costs, "project")
    monthly_costs = aggregate_monthly_costs(cloud_costs)
    validate_cost_reconciliation(
        total_cost,
        [by_provider, by_service, by_project, monthly_costs],
    )

    summary = st.columns(4)
    summary[0].metric("Total cloud cost", "${:,.2f}".format(total_cost))
    summary[1].metric("Cost records", "{:,}".format(len(cloud_costs)))
    summary[2].metric(
        "Cloud providers",
        int(cloud_costs["cloud_provider"].nunique()),
    )
    summary[3].metric("Services", int(cloud_costs["service"].nunique()))

    style_section_header("MONTHLY CLOUD COST")
    figure = px.line(
        monthly_costs,
        x="month",
        y="total_cloud_cost_usd",
        markers=True,
        color_discrete_sequence=[LIGHT_CHART_COLORS[0]],
    )
    figure.update_layout(
        xaxis_title="Month",
        yaxis_title="Cloud Cost (USD)",
        showlegend=False,
    )
    figure.update_xaxes(tickformat="%b %Y")
    figure.update_yaxes(tickprefix="$", separatethousands=True)
    figure.update_traces(
        hovertemplate="%{x|%B %Y}<br>$%{y:,.2f}<extra></extra>"
    )
    st.plotly_chart(style_dashboard_plotly_chart(figure), width="stretch")

    left, right = st.columns(2)
    with left:
        _render_cost_bar(by_provider, "cloud_provider", "COST BY CLOUD PROVIDER")
    with right:
        _render_cost_bar(by_service, "service", "COST BY SERVICE")

    _render_cost_bar(by_project, "project", "COST BY PROJECT")
