import streamlit as st
from pathlib import Path

st.set_page_config(page_title="FinOpsFlow", layout="wide")

from common.premium_theme import apply_theme
apply_theme()
st.sidebar.title("FinOpsFlow v0.4.9")
from common.cloud_bootstrap import ensure_warehouse, WarehouseStartupError

try:
    with st.spinner("Preparing billing warehouse..."):
        ensure_warehouse(Path(__file__).resolve().parent)
except WarehouseStartupError as error:
    st.error(str(error))
    st.stop()

pages = [
    st.Page("dashboards/01_Executive_Overview/dashboard.py", title="Executive Overview", url_path="executive_overview", default=True),
    st.Page("dashboards/02_Cloud_Cost_Analysis/dashboard.py", title="Cloud Cost Analysis", url_path="cloud_cost_analysis", default=False),
    st.Page("dashboards/03_Unit_Economics/dashboard.py", title="Unit Economics", url_path="unit_economics", default=False),
    st.Page("dashboards/04_Cost_Allocation/dashboard.py", title="Cost Allocation", url_path="cost_allocation", default=False),
    st.Page("dashboards/05_Anomaly_Detection/dashboard.py", title="Anomaly Detection", url_path="anomaly_detection", default=False),
    st.Page("dashboards/06_Cost_Optimization/dashboard.py", title="Cost Optimization", url_path="cost_optimization", default=False),
    st.Page("dashboards/07_FinOps_Action_Center/dashboard.py", title="FinOps Action Center", url_path="action_center"),
]
st.navigation(pages).run()
