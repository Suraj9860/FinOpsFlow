"""Reconciled month-over-month cost attribution over fully observed billing months."""
from common.export_safety import safe_csv
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP


DIMENSIONS = {
    "Cloud provider": "ProviderName",
    "Cloud service": "ServiceName",
    "Region": "RegionName",
    "Business unit": "BusinessUnit",
}
BASES = {"Effective cost": "EffectiveCost", "Billed cost": "BilledCost"}


class CoverageError(ValueError):
    """One or more selected providers lack daily observations."""


def month_end(month):
    return month.replace(day=monthrange(month.year, month.month)[1])


def previous_month(month):
    return (month.replace(day=1) - timedelta(days=1)).replace(day=1)


def next_month(month):
    return month_end(month) + timedelta(days=1)


def comparison_months(start, end):
    """Current-month choices whose previous adjacent full month is also selected."""
    if start > end:
        return []
    month = start.replace(day=1)
    if start.day != 1:
        month = next_month(month)
    full = []
    while month_end(month) <= end:
        full.append(month)
        month = next_month(month)
    return full[1:]


def cents(value):
    """Convert the warehouse's fixed-point two-decimal cost to exact integer cents."""
    amount = Decimal(str(value))
    if not amount.is_finite() or amount != amount.quantize(Decimal("0.01")):
        raise ValueError("Expected finite two-decimal warehouse costs.")
    return int(amount * 100)


def as_money(value):
    return Decimal(value) / 100


def percent_change(before, after):
    if before <= 0:
        return None
    return (Decimal(after - before) * 100 / before).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def category_label(key):
    if key is None:
        return "[Missing value]"
    if not str(key).strip():
        return "[Blank value]"
    return str(key)


def drivers(prior, current):
    """Compare mappings of category -> (cost cents, record count)."""
    result = []
    for key in prior.keys() | current.keys():
        old, old_n = prior.get(key, (0, 0))
        new, new_n = current.get(key, (0, 0))
        if old_n < 0 or new_n < 0 or (not old_n and old) or (not new_n and new):
            raise ValueError("Missing records cannot have nonzero cost.")
        status = ("Newly observed" if not old_n else
                  "No longer observed" if not new_n else "Observed both months")
        result.append({
            "category": category_label(key), "prior_cents": old,
            "current_cents": new, "change_cents": new - old,
            "change_pct": percent_change(old, new),
            "prior_records": old_n, "current_records": new_n,
            "presence": status,
        })
    return sorted(result, key=lambda r: (
        -abs(r["change_cents"]), r["category"], r["prior_cents"], r["current_cents"]
    ))


def bridge(rows, limit=8):
    """Keep largest absolute movements; retain omitted increases and decreases separately."""
    if not isinstance(limit, int) or limit < 1:
        raise ValueError("Chart limit must be positive.")
    moving = sorted((r for r in rows if r["change_cents"]), key=lambda r: (
        -abs(r["change_cents"]), r["category"], r["change_cents"]
    ))
    visible = [(r["category"], r["change_cents"]) for r in moving[:limit]]
    for positive, name in ((True, "Other increases"), (False, "Other decreases")):
        tail = [r["change_cents"] for r in moving[limit:]
                if (r["change_cents"] > 0) == positive]
        if tail:
            visible.append((f"{name} ({len(tail)})", sum(tail)))
    return visible


def totals(rows):
    old = sum(r["prior_cents"] for r in rows)
    new = sum(r["current_cents"] for r in rows)
    increase = sum(max(0, r["change_cents"]) for r in rows)
    decrease = sum(min(0, r["change_cents"]) for r in rows)
    if increase + decrease != new - old:
        raise ValueError("Cost bridge did not reconcile.")
    return old, new, increase, decrease


def _month_data(ctx, month, dimension, basis, query):
    where, params, revision, _ = ctx
    scope = (params[0], month, month_end(month), *params[3:])
    expected = monthrange(month.year, month.month)[1]
    # Independent baseline total from the provider-level rollup. Costs are exact
    # DECIMAL(20,2) in the warehouse; VARCHAR prevents conversion to float in .df().
    by_provider = query(
        f"SELECT ProviderName AS provider, COUNT(DISTINCT ChargePeriodStart) AS days, "
        f"CAST(SUM({basis}) AS VARCHAR) AS cost, COUNT(*) AS records "
        "FROM billing" + where + " GROUP BY 1", scope, revision)
    providers = {row.provider: (int(row.days), cents(row.cost), int(row.records))
                 for row in by_provider.itertuples(index=False)}
    missing = [(name, providers.get(name, (0, 0, 0))[0]) for name in params[3:]
               if providers.get(name, (0, 0, 0))[0] != expected]
    if missing:
        detail = ", ".join(f"{name}: {observed}/{expected} days" for name, observed in missing)
        raise CoverageError(f"{month:%B %Y} has incomplete observed coverage ({detail}).")
    baseline = sum(v[1] for v in providers.values())
    records = sum(v[2] for v in providers.values())
    grouped = query(
        f"SELECT {dimension} AS category, CAST(SUM({basis}) AS VARCHAR) AS cost, "
        "COUNT(*) AS records FROM billing" + where + " GROUP BY 1", scope, revision)
    result = {row.category: (cents(row.cost), int(row.records))
              for row in grouped.itertuples(index=False)}
    if (sum(v[0] for v in result.values()) != baseline
            or sum(v[1] for v in result.values()) != records):
        raise ValueError("Category totals do not reconcile to provider totals.")
    return result, baseline, records


def load_comparison(ctx, month, dimension, basis, query):
    """Query both months with the same currency and provider scope; fail closed."""
    if dimension not in DIMENSIONS.values() or basis not in BASES.values():
        raise ValueError("Unsupported grouping or cost measure.")
    if not ctx[1][3:]:
        raise ValueError("Choose at least one provider.")
    if month not in comparison_months(ctx[1][1], ctx[1][2]):
        raise ValueError("Select two adjacent full calendar months inside the billing period.")
    prior, prior_total, prior_n = _month_data(ctx, previous_month(month), dimension, basis, query)
    current, current_total, current_n = _month_data(ctx, month, dimension, basis, query)
    rows = drivers(prior, current)
    old, new, _, _ = totals(rows)
    if (old, new) != (prior_total, current_total):
        raise ValueError("Change attribution did not reconcile.")
    if (sum(x["prior_records"] for x in rows), sum(x["current_records"] for x in rows)) != (prior_n, current_n):
        raise ValueError("Record counts did not reconcile.")
    return rows


def render_cost_variance(ctx):
    import pandas as pd
    import plotly.graph_objects as go
    import streamlit as st
    from common.presentation import chart, money
    from common.sql_analytics import query

    _, params, _, currency = ctx
    st.divider()
    st.subheader("Monthly cost variance & drivers")
    st.caption("Compare two consecutive fully observed calendar months using the same provider "
               "and currency filters. Signed net costs include credits; changes are not confirmed "
               "savings or proof of underlying pricing or usage changes.")
    choices = comparison_months(params[1], params[2])
    if not choices:
        st.info("Select at least two adjacent full calendar months in the billing period.")
        return
    a, b, c = st.columns(3)
    month = a.selectbox("Comparison month", choices[::-1],
                        format_func=lambda m: m.strftime("%B %Y"), key="variance046_month")
    grouping = b.selectbox("Explain change by", list(DIMENSIONS), index=1, key="variance046_group")
    basis_label = c.selectbox("Variance cost basis", list(BASES), key="variance046_basis")
    previous = previous_month(month)
    try:
        rows = load_comparison(ctx, month, DIMENSIONS[grouping], BASES[basis_label], query)
    except CoverageError as error:
        st.warning(str(error) + " Choose another comparison month or provider scope. "
                   "Missing billing days are not treated as zero.")
        return
    except (ValueError, ArithmeticError) as error:
        st.error(f"Cost comparison could not be reconciled: {error}")
        return
    if not rows:
        st.info("No matching categories.")
        return

    old, new, increase, decrease = totals(rows)
    change = new - old
    pct = percent_change(old, new)
    a, b, c = st.columns(3)
    a.metric(f"{previous:%b %Y} net cost", money(as_money(old), currency))
    b.metric(f"{month:%b %Y} net cost", money(as_money(new), currency))
    c.metric("Net month-over-month change", money(as_money(change), currency),
             f"{pct:+.2f}%" if pct is not None else None, delta_color="inverse",
             help="Current minus prior month; percentage is unavailable for nonpositive prior cost.")
    a, b = st.columns(2)
    a.metric("Total upward contributions", money(as_money(increase), currency))
    b.metric("Total downward contributions", money(as_money(decrease), currency))
    st.success("Both months reconcile exactly to provider totals, including all signed contributions.")

    moves = bridge(rows)
    # Use unique chart positions, with human-readable tick labels. This avoids
    # accidental collision between a data category and a generated subtotal label.
    labels = [f"{previous:%b %Y}"] + [name for name, _ in moves] + [f"{month:%b %Y}"]
    values = [old] + [v for _, v in moves] + [0]
    pos = list(range(len(labels)))
    waterfall = go.Figure(go.Waterfall(
        x=pos, y=[float(as_money(v)) for v in values],
        measure=["absolute"] + ["relative"] * len(moves) + ["total"],
        text=[money(as_money(v), currency) for v in values[:-1]] + [money(as_money(new), currency)],
        textposition="outside", cliponaxis=False,
        customdata=labels, hovertemplate="%{customdata}: %{text}<extra></extra>",
        increasing={"marker": {"color": "#FB7185"}},
        decreasing={"marker": {"color": "#34D399"}},
        totals={"marker": {"color": "#38BDF8"}},
        connector={"line": {"color": "#94A3B8", "dash": "dot"}}))
    waterfall.update_layout(title="From prior month to current month",
                            xaxis={"tickmode": "array", "tickvals": pos, "ticktext": labels,
                                   "tickangle": -25, "automargin": True},
                            yaxis_title=f"Net cost ({currency})", showlegend=False)
    chart(waterfall, 480)
    st.caption("Showing up to eight largest absolute movements. Any remaining positive and "
               "negative movements are grouped separately. Full detail is available below.")

    st.subheader("What changed?")
    up = next((r for r in rows if r["change_cents"] > 0), None)
    down = next((r for r in rows if r["change_cents"] < 0), None)
    if up:
        st.write(f"Largest upward contributor: **{up['category']}** — "
                 f"{money(as_money(up['change_cents']), currency)}. "
                 "Review usage, rates and billing events before taking action.")
    if down:
        st.write(f"Largest downward contributor: **{down['category']}** — "
                 f"{money(as_money(down['change_cents']), currency)}. "
                 "Check credits, workload changes and contractual adjustments.")
    if not up and not down:
        st.write("No category-level net cost movement between these months.")
    st.caption(f"{previous:%B %Y} ({monthrange(previous.year, previous.month)[1]} days) vs "
               f"{month:%B %Y} ({monthrange(month.year, month.month)[1]} days). "
               "Calendar month lengths differ; figures are not normalized per day. "
               "Observed daily coverage for each selected provider is checked, but does not "
               "prove invoice completeness.")

    out = pd.DataFrame([{
        "Category": r["category"],
        "Prior cost": float(as_money(r["prior_cents"])),
        "Current cost": float(as_money(r["current_cents"])),
        "Change": float(as_money(r["change_cents"])),
        "Change %": float(r["change_pct"]) if r["change_pct"] is not None else None,
        "Prior records": r["prior_records"], "Current records": r["current_records"],
        "Observation": r["presence"]
    } for r in rows])
    st.dataframe(out, hide_index=True, width="stretch",
                 column_config={name: st.column_config.NumberColumn(name, format="%.2f")
                                for name in ("Prior cost", "Current cost", "Change", "Change %")})
    export = out.copy()
    for name, field in (("Prior cost", "prior_cents"), ("Current cost", "current_cents"), ("Change", "change_cents")):
        export[name] = [f"{as_money(r[field]):.2f}" for r in rows]
    export["Change %"] = [str(r["change_pct"]) if r["change_pct"] is not None else "" for r in rows]
    export["Prior month"] = previous.strftime("%Y-%m")
    export["Current month"] = month.strftime("%Y-%m")
    export["Currency"] = currency
    export["Cost basis"] = basis_label
    export["Grouping"] = grouping
    export["Providers"] = ", ".join(map(str, params[3:]))
    from common.sql_analytics import provenance
    export["Data provenance"] = provenance()
    st.download_button("Export cost variance report", safe_csv(export),
                       f"finopsflow_cost_variance_{month:%Y_%m}.csv", "text/csv", key="variance046_export")
