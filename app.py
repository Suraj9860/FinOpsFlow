"""Main Streamlit application for FinOpsFlow."""

from typing import Callable, Dict, Optional

import duckdb
import streamlit as st

from dashboards.executive_overview import render as render_executive_overview
from dashboards.cloud_analysis import render as render_cloud_analysis
from dashboards.data_ingestion import render as render_data_ingestion
from dashboards.uploaded_cost_analysis import render as render_uploaded_cost_analysis
from dashboards.cost_allocation import render as render_cost_allocation
from dashboards.unit_economics import render as render_unit_economics
from dashboards.anomaly_detection import render as render_anomaly_detection
from dashboards.cost_optimization import render as render_cost_optimization
from utils.theme import (
    DASHBOARD_THEMES,
    apply_dashboard_theme,
    style_section_header,
)


PAGE_RENDERERS: Dict[str, Optional[Callable[[], None]]] = {
    "Executive Overview": render_executive_overview,
    "Cloud Cost Analysis": render_cloud_analysis,
    "Cloud Cost Data Ingestion": render_data_ingestion,
    "Uploaded Cost Analysis": render_uploaded_cost_analysis,
    "Unit Economics": render_unit_economics,
    "Cost Allocation": render_cost_allocation,
    "Anomaly Detection": render_anomaly_detection,
    "Cost Optimization": render_cost_optimization,
}


def _render_placeholder(page_name: str) -> None:
    """Show an honest under-development state for pages without an owner renderer."""
    apply_dashboard_theme()
    st.caption("FINOPS ANALYTICS")
    st.title(page_name)
    style_section_header("UNDER DEVELOPMENT")
    st.info(
        "This dashboard is under development and will be added when its owning "
        "team is ready. No placeholder data or functionality is being shown."
    )


def _render_dashboard(page_name: str) -> None:
    """Call a functional dashboard renderer or show its development message."""
    renderer = PAGE_RENDERERS[page_name]
    if renderer is None:
        _render_placeholder(page_name)
        return

    try:
        renderer()
    except (duckdb.Error, OSError) as error:
        st.error("FinOpsFlow could not access the shared DuckDB database.")
        st.info(
            "From the project root, run `python database.py` to initialize or "
            "reload the shared database, then try the dashboard again."
        )
        st.code(str(error))


def main() -> None:
    """Configure the app and render the page selected in the sidebar."""
    st.set_page_config(
        page_title="FinOpsFlow",
        page_icon="💼",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    with st.sidebar:
        st.markdown("## ☁️ FinOpsFlow")
        st.caption("CLOUD FINANCIAL MANAGEMENT")
        st.divider()
        st.selectbox(
            "Dashboard theme",
            options=DASHBOARD_THEMES,
            key="dashboard_theme",
            help="Choose an appearance for the full FinOpsFlow dashboard.",
        )
        st.divider()
        selected_page = st.radio(
            "Navigation",
            options=list(PAGE_RENDERERS),
            index=0,
            key="main_navigation",
        )
        st.divider()
        st.caption("Shared DuckDB database · USD")

    _render_dashboard(selected_page)


if __name__ == "__main__":
    main()
