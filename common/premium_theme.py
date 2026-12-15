"""Shared Midnight Gradient styling for FinOpsFlow."""
import streamlit as st

CSS = """
<style>
[data-testid="stAppViewContainer"] {
 background: radial-gradient(ellipse at 95% 0%, #173c50 0%, transparent 45%), radial-gradient(ellipse at 15% 10%, #202c59 0%, transparent 48%), linear-gradient(145deg,#080f20,#101c32 65%,#102b39);
}
[data-testid="stHeader"] {background: transparent;}
[data-testid="stSidebar"] {background: linear-gradient(180deg,#111d34,#0b1426); border-right:1px solid #334766;}
[data-testid="stSidebarNav"] a {border-radius:10px; margin:3px 0; transition:background .15s ease;}
[data-testid="stSidebarNav"] a:hover {background:#263e5d;}
[data-testid="stMetric"] {background:rgba(31,49,77,.78); border:1px solid #405675; border-radius:16px; padding:16px; box-shadow:0 6px 20px #0003;}
[data-testid="stMetricValue"] {font-size:clamp(1.15rem,2vw,1.85rem);}
[data-testid="stPlotlyChart"] {background:rgba(17,30,50,.62); border:1px solid #344963; border-radius:16px; padding:10px;}
[data-testid="stDataFrame"] {border:1px solid #405675; border-radius:12px; overflow:hidden;}
[data-testid="stButton"] button, [data-testid="stDownloadButton"] button {border-radius:10px; border-color:#54779b;}
[data-testid="stButton"] button:hover, [data-testid="stDownloadButton"] button:hover {border-color:#38bdf8;}
.block-container {padding-top:3rem; padding-bottom:3rem;}
h1,h2,h3 {letter-spacing:-.025em;}
@media (prefers-reduced-motion: reduce) { * {transition:none !important;} }
</style>
"""

def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)
    st.sidebar.caption("Cloud Cost Intelligence | Suraj Molawade & Team")
