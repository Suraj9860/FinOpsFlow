import streamlit as st
from common.data import filtered_data

st.title('Cost Optimization')
st.info("Starter page - assigned to Member 4. Dashboard implementation pending.")
df, currency, dates = filtered_data()
st.metric("Available billing records", f"{len(df):,}")
st.caption("Shared billing data preview; no completed analytics on this page yet.")
st.dataframe(df.head(20))
