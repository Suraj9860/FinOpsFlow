import streamlit as st
import plotly.express as px
from common.data import filtered_data
st.title("Executive Overview")
df, currency, dates = filtered_data()
billed, effective = df.BilledCost.sum(), df.EffectiveCost.sum()
days = (dates[1]-dates[0]).days+1
for col,(label,value) in zip(st.columns(4), [("Billed cost",billed),("Effective cost",effective),("Daily average billed cost",billed/days),("Billed minus effective",billed-effective)]):
    col.metric(label,f"{currency} {value:,.2f}")
st.caption("Billed minus effective cost is an accounting difference, not verified savings.")
monthly = df.assign(Month=df.Date.dt.to_period("M").astype(str)).groupby("Month",as_index=False)[["BilledCost","EffectiveCost"]].sum()
st.plotly_chart(px.line(monthly,x="Month",y=["BilledCost","EffectiveCost"],markers=True,title="Monthly cost trend"),use_container_width=True)
provider = df.groupby("ProviderName",as_index=False).BilledCost.sum().sort_values("BilledCost",ascending=False)
st.plotly_chart(px.bar(provider,x="ProviderName",y="BilledCost",color="ProviderName",title="Net billed cost by provider"),use_container_width=True)
st.write(f"Highest net billed cost: {provider.iloc[0].ProviderName} ({currency} {provider.iloc[0].BilledCost:,.2f}).")
st.download_button("Export monthly summary",monthly.to_csv(index=False),"monthly_summary.csv","text/csv")
