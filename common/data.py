from pathlib import Path
import pandas as pd
import streamlit as st
ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["ChargePeriodStart", "ProviderName", "ServiceName", "BillingCurrency", "BilledCost", "EffectiveCost"]
@st.cache_data
def load(path):
    df = pd.read_parquet(path) if str(path).endswith(".parquet") else pd.read_csv(path)
    missing = set(REQUIRED) - set(df.columns)
    if missing: raise ValueError(f"Missing columns: {sorted(missing)}")
    df["Date"] = pd.to_datetime(df.ChargePeriodStart, errors="coerce", utc=True).dt.tz_convert(None).dt.normalize()
    for c in ["BilledCost", "EffectiveCost"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if df[["Date", "BilledCost", "EffectiveCost", "BillingCurrency"]].isna().any().any():
        raise ValueError("Invalid dates, costs or currency: validate source before analysis.")
    for c in ["ProviderName", "ServiceName", "RegionName", "ResourceId", "ChargeCategory", "BusinessUnit"]:
        if c not in df: df[c] = "Unknown"
        df[c] = df[c].fillna("Unknown")
    return df

def filtered_data():
    path = st.sidebar.text_input("Local billing file", "data/FinOpsFlow_Billing.csv", key="billing_path")
    try: df = load(str(ROOT / path))
    except Exception as e: st.error(str(e)); st.stop()
    st.caption("Synthetic demo data" if path == "data/FinOpsFlow_Billing.csv" else "User-supplied data — provenance not verified")
    currency = st.sidebar.selectbox("Currency", sorted(df.BillingCurrency.unique()))
    providers = sorted(df.ProviderName.unique())
    selected = st.sidebar.multiselect("Providers", providers, default=providers)
    dates = st.sidebar.date_input("Period", (df.Date.min().date(), df.Date.max().date()))
    if len(dates) != 2: st.stop()
    out = df[df.BillingCurrency.eq(currency) & df.ProviderName.isin(selected) & df.Date.between(*map(pd.Timestamp, dates))].copy()
    if out.empty: st.warning("No matching records"); st.stop()
    return out, currency, dates
