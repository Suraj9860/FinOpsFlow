"""Multi-service optimization scenarios, with signed portfolio reconciliation."""
from common.export_safety import safe_csv
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from calendar import monthrange
from hashlib import sha256

from common.cost_variance import as_money, cents, month_end, next_month
from common.optimization import recommendation

BASES = {"Effective cost": "EffectiveCost", "Billed cost": "BilledCost"}


class CoverageError(ValueError):
    """Selected provider/month lacks one or more daily billing observations."""


def full_months(start, end):
    month = start.replace(day=1)
    if start.day != 1:
        month = next_month(month)
    result = []
    while month_end(month) <= end:
        result.append(month)
        month = next_month(month)
    return result


def load_portfolio(ctx, month, basis, query):
    """Return exact cents by distinct provider/service; verify daily coverage and totals."""
    where, params, revision, _ = ctx
    if basis not in BASES.values() or month not in full_months(params[1], params[2]):
        raise ValueError("Unsupported cost basis or incomplete selected calendar month.")
    if not params[3:]:
        raise ValueError("Select at least one provider.")
    scope = (params[0], month, month_end(month), *params[3:])
    expected = monthrange(month.year, month.month)[1]
    provider_rows = query(
        f"SELECT ProviderName AS provider, COUNT(DISTINCT ChargePeriodStart) AS days, "
        f"CAST(SUM({basis}) AS VARCHAR) AS cost, COUNT(*) AS records FROM billing"
        + where + " GROUP BY 1", scope, revision)
    providers = {r.provider: (int(r.days), cents(r.cost), int(r.records))
                 for r in provider_rows.itertuples(index=False)}
    missing = [(p, providers.get(p, (0, 0, 0))[0]) for p in params[3:]
               if providers.get(p, (0, 0, 0))[0] != expected]
    if missing:
        details = ", ".join(f"{p}: {n}/{expected} days" for p, n in missing)
        raise CoverageError(f"{month:%B %Y} lacks complete observed coverage ({details}).")
    group_rows = query(
        f"SELECT ProviderName AS provider, ServiceName AS service, "
        f"CAST(SUM({basis}) AS VARCHAR) AS cost, COUNT(*) AS records FROM billing"
        + where + " GROUP BY 1,2", scope, revision)
    groups = {}
    rollups = {}
    for r in group_rows.itertuples(index=False):
        key = (r.provider, r.service)
        if key in groups:
            raise ValueError("Duplicate provider/service group.")
        value, n = cents(r.cost), int(r.records)
        if n < 1:
            raise ValueError("Invalid group record count.")
        groups[key] = value
        previous_cost, previous_n = rollups.get(r.provider, (0, 0))
        rollups[r.provider] = (previous_cost + value, previous_n + n)
    if rollups != {p: (v[1], v[2]) for p, v in providers.items()}:
        raise ValueError("Service totals or counts do not reconcile to provider totals.")
    return groups


def validate_rate(value):
    rate = Decimal(str(value))
    if not rate.is_finite() or not Decimal(0) <= rate <= Decimal(50):
        raise ValueError("Reduction rate must be between 0 and 50 percent.")
    return rate


def plan(groups, rates, implementation_cents=0):
    """Apply one user-defined rate per unique positive-net provider/service.

    Unselected, zero and negative net groups remain unchanged. No utilization,
    price changes, implementation feasibility or future usage is inferred.
    """
    if not isinstance(implementation_cents, int) or implementation_cents < 0:
        raise ValueError("Implementation cost must be nonnegative integer cents.")
    if any(not isinstance(value, int) for value in groups.values()):
        raise ValueError("Portfolio costs must be integer cents.")
    if not set(rates).issubset(groups):
        raise ValueError("Selected services are outside the scoped portfolio.")
    rows = []
    for key, rate_raw in rates.items():
        base = groups[key]
        if base <= 0:
            raise ValueError("Only positive net service costs can be reduced.")
        rate = validate_rate(rate_raw)
        reduction = int((Decimal(base) * rate / 100).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP))
        rows.append({"provider": key[0], "service": key[1], "baseline_cents": base,
                     "rate": rate, "reduction_cents": reduction,
                     "remaining_cents": base - reduction,
                     "annualized_cents": reduction * 12,
                     "investigation": recommendation(str(key[1]))})
    rows.sort(key=lambda r: (-r["reduction_cents"], -r["baseline_cents"],
                             str(r["provider"]), str(r["service"])))
    reduction = sum(r["reduction_cents"] for r in rows)
    baseline = sum(groups.values())
    selected = sum(r["baseline_cents"] for r in rows)
    positive = sum(v for v in groups.values() if v > 0)
    projected = baseline - reduction
    annualized = reduction * 12
    untouched = sum(v for k,v in groups.items() if k not in rates)
    if (sum(r["remaining_cents"] for r in rows) + untouched != projected
            or reduction > selected or selected > positive):
        raise ValueError("Scenario reconciliation failed.")
    payback = (Decimal(implementation_cents) / reduction).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP) if reduction else None
    return rows, {
        "baseline_cents": baseline, "positive_group_cents": positive,
        "selected_cents": selected, "unchanged_cents": untouched,
        "monthly_reduction_cents": reduction, "projected_monthly_cents": projected,
        "annualized_reduction_cents": annualized,
        "annualized_baseline_cents": baseline * 12,
        "annualized_projected_cents": projected * 12,
        "implementation_cents": implementation_cents,
        "first_year_net_benefit_cents": annualized - implementation_cents,
        "payback_months": payback,
    }


def render_optimization_planner(ctx):
    import pandas as pd
    import plotly.graph_objects as go
    import streamlit as st
    from common.presentation import chart, compact, money
    from common.sql_analytics import query

    _, params, revision, currency = ctx
    st.divider()
    st.subheader("Savings scenario planner")
    st.info("Illustrative savings on selected historical billing, not confirmed opportunities "
            "or future forecasts. The scenario reduces positive net provider/service groups only; "
            "net credit groups and all unselected groups stay unchanged.")
    months = full_months(params[1], params[2])
    if not months:
        st.warning("Select at least one full calendar month within the billing period.")
        return
    left, right = st.columns(2)
    month = left.selectbox("Monthly baseline", months[::-1], format_func=lambda d:d.strftime("%B %Y"),
                           key="opt047_month")
    basis_label = right.selectbox("Scenario cost basis", list(BASES), key="opt047_basis")
    try:
        groups = load_portfolio(ctx, month, BASES[basis_label], query)
    except CoverageError as error:
        st.warning(str(error) + " Select another month or provider scope. Missing days are not zero.")
        return
    except (ValueError, ArithmeticError) as error:
        st.error(f"Portfolio validation failed: {error}")
        return
    eligible = sorted((k for k,v in groups.items() if v > 0),
                      key=lambda k:(-groups[k], str(k[0]), str(k[1])))
    if not eligible:
        st.info("No positive net service group is available for this scenario.")
        return
    scope_key = sha256(repr((params, month, basis_label, revision)).encode()).hexdigest()[:16]
    def fmt(k):
        return f"{k[0]} / {k[1]} — {compact(as_money(groups[k]), currency)}"
    chosen = st.multiselect("Services to model", eligible, default=eligible[:5], format_func=fmt,
                            key="opt047_groups_"+scope_key,
                            help="Each provider/service pair can appear only once. The default selects the five highest positive net costs.")
    if not chosen:
        st.info("Select one or more services to build a scenario.")
        return
    mode = st.radio("Reduction assumptions", ["Same rate for every selected service", "Customize by service"],
                    horizontal=True, key="opt047_mode")
    base_pct = st.slider("Hypothetical reduction (%)", 0, 50, 10, key="opt047_base_rate",
                         help="Your planning assumption, not a recommended or verified achievable percentage.")
    rates = dict.fromkeys(chosen, base_pct)
    if mode == "Customize by service":
        with st.expander("Set individual service reduction rates", expanded=True):
            for k in chosen:
                tag = sha256(repr((scope_key,k)).encode()).hexdigest()[:18]
                rates[k] = st.slider(f"{k[0]} / {k[1]} reduction (%)", 0, 50, base_pct,
                                    key="opt047_rate_"+tag)
    setup = st.number_input(f"One-time implementation cost ({currency})", min_value=0.0,
                            value=0.0, step=100.0, format="%.2f", key="opt047_setup_"+scope_key,
                            help="Optional assumed one-time cost; excludes ongoing costs unless you account for them in the reduction rates.")
    try:
        rows, summary = plan(groups, rates, cents(str(setup)))
    except (ValueError, ArithmeticError) as error:
        st.error(f"Invalid scenario: {error}")
        return
    def val(key):
        return money(as_money(summary[key]), currency)
    st.caption(f"{month:%B %Y} baseline • {basis_label} • {currency} • "
               f"{', '.join(map(str, params[3:]))}. Each selected provider has billing observations "
               "on every day of the baseline month; this is not proof of invoice completeness.")
    a,b,c = st.columns(3)
    a.metric("Monthly portfolio net cost", val("baseline_cents"))
    b.metric("Scenario monthly reduction", val("monthly_reduction_cents"))
    c.metric("Scenario remaining monthly cost", val("projected_monthly_cents"))
    a,b,c = st.columns(3)
    a.metric("Annualized gross reduction", val("annualized_reduction_cents"))
    b.metric("First-year net scenario benefit", val("first_year_net_benefit_cents"),
             help="Annualized gross reduction minus the assumed one-time implementation cost.")
    pb = summary["payback_months"]
    c.metric("Simple scenario payback", f"{pb:,.2f} months" if pb is not None else "N/A",
             help="One-time implementation cost divided by hypothetical monthly reduction. No discounting.")
    st.caption("Annualized values equal 12 × the selected month scenario. Assumes the same monthly "
               "baseline and immediate reduction for 12 months, unchanged credits, no growth, "
               "no seasonality and no recurring implementation expense. They are not forecasts.")
    if summary["first_year_net_benefit_cents"] < 0:
        st.warning("Under these assumptions, the one-time cost exceeds the annualized gross reduction.")
    if summary["projected_monthly_cents"] < 0:
        st.warning("Signed projected portfolio net cost is negative; review credits and assumptions.")
    st.success("Scenario reconciles: unchanged groups + remaining selected groups = projected portfolio cost.")

    labels = [f"{r['provider']} / {r['service']}" for r in rows]
    # Unique positions avoid merged labels even when external data uses ambiguous group names.
    pos = list(range(len(rows)))
    fig = go.Figure()
    fig.add_bar(y=pos, x=[float(as_money(r["remaining_cents"])) for r in rows],
                orientation="h", name="Remaining cost", marker_color="#38BDF8")
    fig.add_bar(y=pos, x=[float(as_money(r["reduction_cents"])) for r in rows],
                orientation="h", name="Hypothetical reduction", marker_color="#34D399")
    fig.update_layout(barmode="stack", title="Selected services — monthly cost scenario",
                      xaxis_title=f"Net cost ({currency})",
                      yaxis={"tickmode":"array","tickvals":pos,"ticktext":labels,"autorange":"reversed","automargin":True},
                      legend={"orientation":"h","y":1.13})
    chart(fig, max(390, 110+len(rows)*36))
    st.subheader("Prioritized investigation plan")
    st.caption("Ranked by hypothetical monthly reduction, then baseline cost. This is an "
               "assumption-based review order, not a measured utilization or risk score.")
    if rows and rows[0]["reduction_cents"] > 0:
        top = rows[0]
        st.write(f"First review: **{top['provider']} / {top['service']}** — "
                 f"{money(as_money(top['reduction_cents']), currency)} hypothetical monthly reduction. "
                 f"{top['investigation']}")
    detail = pd.DataFrame([{
        "Priority": i+1, "Provider": r["provider"], "Service": r["service"],
        "Monthly baseline": float(as_money(r["baseline_cents"])),
        "Reduction %": float(r["rate"]),
        "Monthly scenario reduction": float(as_money(r["reduction_cents"])),
        "Remaining monthly cost": float(as_money(r["remaining_cents"])),
        "Annualized reduction": float(as_money(r["annualized_cents"])),
        "Investigation": r["investigation"],
    } for i,r in enumerate(rows)])
    currency_cols = {"Monthly baseline":"baseline_cents", "Monthly scenario reduction":"reduction_cents",
                     "Remaining monthly cost":"remaining_cents", "Annualized reduction":"annualized_cents"}
    st.dataframe(detail, hide_index=True, width="stretch",
                 column_config={name:st.column_config.NumberColumn(name,format="%.2f")
                                for name in (*currency_cols,"Reduction %")})
    export = detail.copy()
    for label,key in currency_cols.items():
        export[label] = [f"{as_money(r[key]):.2f}" for r in rows]
    export["Reduction %"] = [str(r["rate"]) for r in rows]
    metadata = {"Baseline month": month.strftime("%Y-%m"), "Currency": currency,
                "Cost basis": basis_label, "Provider scope": ", ".join(map(str, params[3:])),
                "Provenance": "Selected historical billing; hypothetical scenario"}
    for k,v in metadata.items():
        export[k] = v
    summary_export = {k.removesuffix("_cents"): f"{as_money(v):.2f}"
                      for k,v in summary.items() if k.endswith("_cents")}
    summary_export["payback_months"] = str(pb) if pb is not None else ""
    summary_export["selected_groups"] = len(rows)
    summary_export.update(metadata)
    summary_export["Annualization assumption"] = "12 identical months; immediate change; no recurring cost"
    a,b = st.columns(2)
    a.download_button("Export service optimization plan", safe_csv(export),
                      f"finopsflow_optimization_{month:%Y_%m}.csv", "text/csv", key="opt047_detail")
    b.download_button("Export portfolio scenario summary", safe_csv(pd.DataFrame([summary_export])),
                      f"finopsflow_scenario_{month:%Y_%m}.csv", "text/csv", key="opt047_summary")
    # Return the exact displayed scenario to the page-level reporting section.
    return month, basis_label, rows, summary
