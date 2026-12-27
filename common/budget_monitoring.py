from common.export_safety import safe_csv

from datetime import date, timedelta
from calendar import monthrange
from decimal import Decimal, ROUND_HALF_UP


def budget_rows(daily, start, end, monthly_cents, warning=80):
    if end < start or monthly_cents <= 0:
        raise ValueError("Invalid period or budget.")

    rows = []
    month = start.replace(day=1)

    while month <= end:
        days = monthrange(month.year, month.month)[1]
        last = month.replace(day=days)
        lo, hi = max(start, month), min(end, last)
        selected = (hi - lo).days + 1

        planned = int(
            (Decimal(monthly_cents) * selected / days)
            .quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        values = [v for d, v in daily.items() if lo <= d <= hi]
        observed = len(values)
        actual = sum(values) if observed else None
        variance = actual - planned if observed else None
        utilization = (
            actual / planned * 100
            if observed and planned > 0 else None
        )

        if observed < selected:
            status = "Incomplete data"
            if actual is not None and actual > planned:
                status = "Above plan - incomplete data"
        elif actual > planned:
            status = "Over budget"
        elif utilization is not None and utilization >= warning:
            status = "Warning"
        else:
            status = "Within budget"

        rows.append({
            "Month": month.strftime("%Y-%m"),
            "Budget cents": planned,
            "Actual cents": actual,
            "Variance cents": variance,
            "Utilization %": utilization,
            "Observed days": observed,
            "Selected days": selected,
            "Status": status
        })

        month = last + timedelta(days=1)

    return rows


def render_budget(where, params, rev, currency, basis):
    import streamlit as st
    import pandas as pd
    import plotly.express as px
    from common.sql_analytics import query
    from common.presentation import chart

    st.divider()
    st.header("Budget Monitoring")
    st.info(
        "Planning scenario using selected billing. "
        "Budgets are user-defined, not approved company budgets."
    )

    level = st.selectbox(
        "Budget scope",
        ["All selected providers", "Provider", "Business unit"],
        key="budget_scope"
    )

    extra = ""
    extra_params = ()
    owner = "Selected portfolio"

    if level != "All selected providers":
        column = {
            "Provider": "ProviderName",
            "Business unit": "BusinessUnit"
        }[level]

        options = query(
            f"SELECT DISTINCT {column} FROM billing"
            + where
            + f" AND {column} IS NOT NULL ORDER BY 1",
            params, rev
        ).iloc[:, 0].tolist()

        if not options:
            st.warning("No matching cost owners.")
            return

        owner = st.selectbox(
            "Select cost owner", options, key="budget_owner"
        )
        extra = f" AND {column}=?"
        extra_params = (owner,)

    a, b = st.columns(2)

    monthly = a.number_input(
        f"Full monthly budget ({currency})",
        min_value=1.0,
        value=1000000.0,
        step=10000.0,
        key="budget_monthly"
    )

    warning = b.slider(
        "Budget warning threshold (%)",
        50, 100, 80,
        key="budget_warning"
    )

    st.caption(
        "The same monthly budget applies to every selected month. "
        "Partial months are prorated by calendar days. "
        "Missing observations are not assumed to be zero."
    )

    if basis not in ("BilledCost", "EffectiveCost"):
        raise ValueError("Unsupported cost basis.")

    data = query(
        f"SELECT ChargePeriodStart AS day, "
        f"CAST(SUM({basis})*100 AS BIGINT) AS cents "
        "FROM billing" + where + extra
        + " GROUP BY 1 ORDER BY 1",
        tuple(params) + extra_params,
        rev
    )

    daily = {
        pd.Timestamp(r.day).date(): int(r.cents)
        for r in data.itertuples(index=False)
    }

    rows = budget_rows(
        daily, params[1], params[2],
        int(Decimal(str(monthly)) * 100),
        warning
    )

    df = pd.DataFrame(rows)

    for col in ["Budget cents", "Actual cents", "Variance cents"]:
        df[col] = df[col].astype("Int64")

    planned = int(df["Budget cents"].sum()) / 100
    observed = int(df["Observed days"].sum())
    spent = int(df["Actual cents"].sum()) / 100

    a, b, c, d = st.columns(4)

    a.metric("Planned budget", f"{currency} {planned:,.2f}")

    b.metric(
        "Observed spend",
        f"{currency} {spent:,.2f}" if observed else "N/A"
    )

    c.metric(
        "Remaining vs plan",
        f"{currency} {planned-spent:,.2f}" if observed else "N/A"
    )

    d.metric(
        "Budget utilization",
        f"{spent/planned*100:.2f}%"
        if observed and planned else "N/A"
    )

    if observed < int(df["Selected days"].sum()):
        st.warning(
            "Some billing days are missing. "
            "Budget comparisons may be incomplete."
        )

    view = df.copy()

    for col in ["Budget", "Actual", "Variance"]:
        view[col] = view[col + " cents"] / 100

    chart(px.bar(
        view, x="Month", y=["Budget", "Actual"],
        barmode="group",
        title="Monthly budget versus observed cost",
        labels={"value": currency, "variable": "Measure"},
        color_discrete_sequence=["#A78BFA", "#38BDF8"]
    ), 350)

    chart(px.bar(
        view, x="Month", y="Variance",
        color="Status",
        title="Monthly cost variance",
        labels={"Variance": currency}
    ), 320)

    st.dataframe(
        view[[
            "Month", "Budget", "Actual", "Variance",
            "Utilization %", "Observed days",
            "Selected days", "Status"
        ]],
        width="stretch",
        hide_index=True
    )

    df["Currency"] = currency
    df["Cost basis"] = basis
    df["Budget scope"] = owner
    df["Warning threshold %"] = warning

    st.download_button(
        "Export budget report",
        safe_csv(df),
        "budget_monitoring.csv",
        "text/csv",
        key="budget_export"
    )
