from pathlib import Path
import streamlit as st
from common.premium_theme import apply_theme, brand_header, sidebar_footer

st.set_page_config(page_title="FinOpsFlow", page_icon=str(Path(__file__).resolve().parent / 'assets/finopsflow.svg'), layout="wide", initial_sidebar_state="expanded")
apply_theme()
from common.cloud_bootstrap import ensure_warehouse, WarehouseStartupError
from common.sql_analytics import dataset_controls, init_filters, provenance
try:
    with st.spinner("Preparing billing warehouse..."):
        ensure_warehouse(Path(__file__).resolve().parent)
except WarehouseStartupError as error:
    st.error(str(error))
    st.stop()

specs = [
    ("01_Executive_Overview","Executive Overview","executive_overview",":material/space_dashboard:"),
    ("02_Cloud_Cost_Analysis","Cloud Cost Analysis","cloud_cost_analysis",":material/cloud:"),
    ("03_Unit_Economics","Unit Economics","unit_economics",":material/layers:"),
    ("04_Cost_Allocation","Cost Allocation","cost_allocation",":material/account_tree:"),
    ("05_Anomaly_Detection","Anomaly Detection","anomaly_detection",":material/monitoring:"),
    ("06_Cost_Optimization","Cost Optimization","cost_optimization",":material/energy_savings_leaf:"),
]
pages = [st.Page(f"dashboards/{folder}/dashboard.py", title=title, url_path=url, icon=icon, default=i==0) for i,(folder,title,url,icon) in enumerate(specs)]
selected = st.navigation(pages,position="hidden")
brand_header()
for page in pages:
    with st.sidebar.container(key='nav_current' if page.title == selected.title else 'nav_'+page.title.replace(' ','_')):
        st.page_link(page)
sidebar_footer()
subtitles={
    "Executive Overview":"Cloud financial performance, spending trends and key insights at a glance",
    "Cloud Cost Analysis":"Multi-cloud spending, resource-level analytics and billing imports",
    "Unit Economics":"Cloud efficiency per unit of business activity",
    "Cost Allocation":"Business-unit showback and shared cloud cost distribution",
    "Anomaly Detection":"Time-aware cloud cost screening and investigation",
    "Cost Optimization":"Investigation priorities, modeled savings and action tracking",
}
header, controls=st.columns([2.15,1],vertical_alignment="center",gap="medium")
with controls:
    data_col,filter_col=st.columns([1,1])
    dataset_controls(data_col)
    init_filters(filter_col)
with header:
    st.title(selected.title)
    st.caption(subtitles[selected.title]+' · '+provenance())
from common.management_reporting import invalidate_page
invalidate_page(st.session_state,selected.title)
selected.run()
