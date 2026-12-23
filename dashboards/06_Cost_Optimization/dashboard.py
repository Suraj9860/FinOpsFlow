import streamlit as st
import plotly.express as px
from common.data import filtered_data
from common import optimization as opt

st.title("Cost Optimization")
st.caption("Savings levers sized from the service spend mix · cost-anomaly flags · per-unit cost allocation")

df, currency, dates = filtered_data()

INR_RATE = 83.5  # planning rate; overridable in the sidebar widget

# --- currency display toggle (USD ⇄ INR) ---------------------------------
c1, c2 = st.columns([1, 3])
disp = c1.radio("Display currency", ["USD", "INR"])
rate_input = (c2.number_input("USD → INR rate", value=INR_RATE, step=0.5,
                              help="Used to convert billed figures into Indian Rupees")
              if disp == "INR" else INR_RATE)


def inr_group(n: float) -> str:
    """Indian digit grouping: 1,23,45,678."""
    s = f"{int(round(abs(n)))}"
    out, rest = s[-3:], s[:-3]
    while len(rest) > 2:
        out = rest[-2:] + "," + out
        rest = rest[:-2]
    if rest:
        out = rest + "," + out
    return ("-" if n < 0 else "") + out


def money(v: float) -> str:
    """Format a value in the selected display currency."""
    if disp == "INR":
        return "₹" + inr_group(v * float(rate_input))
    return f"{currency} {v:,.0f}"


s = opt.optimization_summary(df)
lev = s["levers"]

# --- headline KPIs --------------------------------------------------------
k1, k2, k3, k4 = st.columns(4)
k1.metric("Billed cost", money(s["billed"]))
k2.metric("Realized discount", money(s["realized_discount"]), f"{s['discount_pct']:.1f}% of bill")
k3.metric("Optimization potential", money(s["potential"]), f"{s['potential_pct']:.1f}% recoverable")
k4.metric("Net w/ credits", money(s["net_with_credits"]), f"incl. {money(s['credits'])} in credits")

st.divider()

# --- savings levers (bar + doughnut) -------------------------------------
l1, l2 = st.columns(2)
if len(lev):
    l1.plotly_chart(
        px.bar(lev, x="class", y="estimated_savings", color="class",
               hover_data=["base_spend", "rate"],
               labels={"estimated_savings": "Est. annual savings", "class": "Cost class",
                       "base_spend": "Base spend", "rate": "Assumed rate"},
               title="Potential savings by lever"),
        use_container_width=True,
    )
    l2.plotly_chart(
        px.pie(values=lev.base_spend, names=lev["class"], hole=0.55,
               title="Base spend by class",
               color_discrete_sequence=["#FF5C3D", "#7B61C4", "#1D7A45", "#40C8E0", "#43CFEE"]),
        use_container_width=True,
    )

# --- lever table + export -------------------------------------------------
st.subheader("Priority levers")
ltab = lev.copy()
ltab["Base spend"] = ltab.base_spend.map(money)
ltab["Est. savings"] = ltab.estimated_savings.map(money)
ltab["Rate"] = (ltab.rate * 100).map(lambda r: f"{r:.0f}%")
ltab["Share of spend"] = ltab.share_of_spend.map(lambda x: f"{x:.1f}%")
st.dataframe(ltab[["class", "lever", "Base spend", "Rate",
                   "Est. savings", "Share of spend"]], use_container_width=True)
st.download_button("Export levers (CSV)",
                   opt.levers(df).to_csv(index=False).encode(),
                   "cost_optimization_levers.csv", "text/csv")

# --- service mix -----------------------------------------------------------
st.subheader("Service cost mix (top 10)")
svc = opt.service_mix(df).head(10)
st.dataframe(svc[["ServiceName", "ProviderName", "ServiceClass",
                  "billed", "share", "discount_pct"]], use_container_width=True)

# --- monthly trend + anomalies ---------------------------------------------
t1, t2 = st.columns([3, 2])
mt = opt.monthly_trend(df)
t1.plotly_chart(
    px.bar(mt, x="Month", y="BilledCost", color="ProviderName",
           title="Monthly spend by provider", labels={"BilledCost": "Billed cost"}),
    use_container_width=True,
)
an = opt.anomalies(df)
flagged = an[an.anomaly]
t2.subheader("Anomaly flags")
if len(flagged):
    t2.dataframe(flagged[["Month", "billed", "mom_pct", "z"]], use_container_width=True)
    t2.caption(f"{len(flagged)} month(s) break ≥1σ above the trailing 3-month mean.")
else:
    t2.info("No single-month anomaly above 1σ — growth is steady, not spike-driven.")

# --- unit economics / cost allocation ----------------------------------------
st.subheader("Cost allocation by business unit")
ue = opt.unit_economics(df)
utab = ue.copy()
utab["FY cost"] = utab.cost.map(money)
utab["Run-rate /mo"] = utab.run_rate_mo.map(money)
utab["Optimizable*"] = utab.optimizable.map(money)
utab["Share"] = utab.share.map(lambda x: f"{x:.1f}%")
st.dataframe(utab[["BusinessUnit", "FY cost", "Run-rate /mo",
                   "Share", "Optimizable*"]], use_container_width=True)
st.caption("*Blended savings rate applied per unit — a starting point for per-unit margin models.")

st.divider()
st.caption(
    "Assumptions: compute 30% (reserved + rightsizing), database 18% (reserved capacity), "
    "storage 20% (lifecycle tiering), data 15% (query governance), network 12% (egress/cache). "
    "Rates are planning figures — validate against provider reserved pricing before committing."
)
