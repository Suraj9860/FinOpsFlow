import streamlit as st
import plotly.express as px
from common.data import filtered_data
st.title("Cloud Cost Analysis")
df,currency,dates=filtered_data()
services=sorted(df.ServiceName.unique())
selected=st.multiselect("Services",services,default=services)
df=df[df.ServiceName.isin(selected)]
if df.empty: st.warning("No matching services"); st.stop()
cols=st.columns(3)
cols[0].metric("Net billed cost",f"{currency} {df.BilledCost.sum():,.2f}")
cols[1].metric("Services",df.ServiceName.nunique())
cols[2].metric("Billing records",f"{len(df):,}")
for dim,title in [("ServiceName","Top 10 services"),("RegionName","Regional cost"),("ChargeCategory","Charge categories"),("ResourceId","Top 10 resources")]:
    summary=df.groupby(dim,as_index=False).BilledCost.sum().sort_values("BilledCost",ascending=False).head(10)
    st.plotly_chart(px.bar(summary,x=dim,y="BilledCost",title=title),use_container_width=True)
summary=df.groupby(["ProviderName","ServiceName"],as_index=False).BilledCost.sum().sort_values("BilledCost",ascending=False)
st.dataframe(summary,use_container_width=True)
st.write(f"Largest provider/service cost: {summary.iloc[0].ProviderName} / {summary.iloc[0].ServiceName} ({currency} {summary.iloc[0].BilledCost:,.2f}).")
st.download_button("Export cost breakdown",summary.to_csv(index=False),"cost_breakdown.csv","text/csv")
