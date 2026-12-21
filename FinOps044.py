
from pathlib import Path
import shutil
import tempfile

CORE = r'''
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
        "Planning scenario using synthetic billing. "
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
        df.to_csv(index=False),
        "budget_monitoring.csv",
        "text/csv",
        key="budget_export"
    )
'''

TESTS = r'''
import unittest
from datetime import date
from common.budget_monitoring import budget_rows


class BudgetTests(unittest.TestCase):

    def test_full_month(self):
        r = budget_rows({}, date(2025, 1, 1),
                        date(2025, 1, 31), 310000)
        self.assertEqual(r[0]["Budget cents"], 310000)

    def test_partial_month(self):
        r = budget_rows({}, date(2025, 1, 1),
                        date(2025, 1, 10), 310000)
        self.assertEqual(r[0]["Budget cents"], 100000)

    def test_missing_data(self):
        r = budget_rows({}, date(2025, 1, 1),
                        date(2025, 1, 1), 310000)
        self.assertEqual(r[0]["Status"], "Incomplete data")

    def test_overspending(self):
        day = date(2025, 1, 1)
        r = budget_rows({day: 20000}, day, day, 310000)
        self.assertEqual(r[0]["Status"], "Over budget")

    def test_warning(self):
        day = date(2025, 1, 1)
        r = budget_rows({day: 9000}, day, day, 310000)
        self.assertEqual(r[0]["Status"], "Warning")

    def test_credit(self):
        day = date(2025, 1, 1)
        r = budget_rows({day: -500}, day, day, 310000)
        self.assertEqual(r[0]["Actual cents"], -500)

    def test_invalid_budget(self):
        day = date(2025, 1, 1)
        with self.assertRaises(ValueError):
            budget_rows({}, day, day, 0)
'''

root = Path(__file__).resolve().parent

app = root / "app.py"
allocation = root / "dashboards/04_Cost_Allocation/dashboard.py"
anomaly = root / "dashboards/05_Anomaly_Detection/dashboard.py"

if not all(p.is_file() for p in [app, allocation, anomaly]):
    raise SystemExit("Place this installer beside app.py.")

old = app.read_text(encoding="utf-8")
page = allocation.read_text(encoding="utf-8")

if old.count("FinOpsFlow v0.4.3") != 1:
    raise SystemExit("Expected FinOpsFlow v0.4.3.")

if "where, params, rev, currency = filters()" not in page:
    raise SystemExit("Unexpected Cost Allocation structure.")

if "render_budget(" in page:
    raise SystemExit("Budget module is already installed.")

files = {
    "app.py": old.replace("v0.4.3", "v0.4.4"),
    "common/budget_monitoring.py": CORE,
    "tests/test_budget_monitoring.py": TESTS,
    "dashboards/04_Cost_Allocation/dashboard.py":
        page + "\n\nfrom common.budget_monitoring import render_budget\n"
        + "render_budget(where, params, rev, currency, basis)\n"
}

anomaly_source = anomaly.read_text(encoding="utf-8")
negative_zero = 'decrease = -flagged.loc[flagged.delta.lt(0),"delta"].sum()'

if negative_zero in anomaly_source:
    files["dashboards/05_Anomaly_Detection/dashboard.py"] = (
        anomaly_source.replace(
            negative_zero,
            'decrease = abs(float(flagged.loc[flagged.delta.lt(0),"delta"].sum()))'
        )
    )

for name, content in files.items():
    compile(content, name, "exec")

for name in ["common/budget_monitoring.py",
             "tests/test_budget_monitoring.py"]:
    if (root / name).exists():
        raise SystemExit("New module conflicts with an existing file.")

from datetime import date

check = {}
exec(compile(CORE, "budget_monitoring.py", "exec"), check)

day = date(2025, 1, 1)
result = check["budget_rows"]({day: 20000}, day, day, 310000)

assert result[0]["Budget cents"] == 10000
assert result[0]["Status"] == "Over budget"

print("Initial calculation check passed.")

if input("Type YES to install v0.4.4: ").strip().upper() != "YES":
    raise SystemExit("Cancelled.")

backup = Path(tempfile.mkdtemp(prefix="FinOpsFlow_044_backup_"))

for name in files:
    target = root / name
    if target.exists():
        saved = backup / name
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, saved)

written = []

try:
    for name, content in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        written.append(name)
        target.write_text(content, encoding="utf-8")
        print("Updated:", name)
except Exception:
    for name in written:
        target = root / name
        saved = backup / name
        if saved.exists():
            shutil.copy2(saved, target)
        elif target.exists():
            target.unlink()
    raise

print("Backup:", backup)
print("FinOpsFlow v0.4.4 installed.")
print("Original dataset unchanged.")

