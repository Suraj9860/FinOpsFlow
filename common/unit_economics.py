"""Auditable unit economics based on daily effective cost and simulated telemetry."""
from decimal import Decimal, ROUND_HALF_UP
import numpy as np
import pandas as pd
from common.remaining_metrics import telemetry

SUM_FIELDS = ["cost_cents", "premium_cost_cents", "standard_cost_cents",
              "active", "premium", "standard", "api_calls"]
RATIO_FIELDS = ["cost_per_active_day", "cost_per_premium_day",
                "cost_per_standard_day", "cost_per_1000_calls"]

def cents(value):
    d = Decimal(str(value))
    if not d.is_finite():
        raise ValueError("Non-finite financial input.")
    return int((d * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

def daily_economics(billing, multiplier=2.0, premium_price=2.50):
    """Model allocation by user-days x relative intensity; amounts held in cents."""
    m = Decimal(str(multiplier))
    price = Decimal(str(premium_price))
    if not m.is_finite() or not Decimal("1") <= m <= Decimal("5"):
        raise ValueError("Premium intensity must be between 1 and 5.")
    if not price.is_finite() or price < 0:
        raise ValueError("Premium daily revenue must be nonnegative.")
    if billing.empty:
        raise ValueError("No billing observations.")
    d = billing[["day", "cost"]].copy()
    d["day"] = pd.to_datetime(d["day"], errors="raise").dt.normalize()
    if d.day.isna().any() or d.day.duplicated().any():
        raise ValueError("Expected one valid cost total per observed day.")
    if not d.day.dt.year.eq(2025).all():
        raise ValueError("The demo telemetry scenario covers 2025 only; select 2025 billing dates.")
    d = d.sort_values("day").reset_index(drop=True)
    t = telemetry(pd.DatetimeIndex(d.day)).drop(columns="revenue")
    d = d.merge(t, on="day", validate="one_to_one")
    d["standard"] = d.active - d.premium
    d["cost_cents"] = d.cost.map(cents)
    def premium_allocation(row):
        weight = Decimal(int(row.premium)) * m
        total = Decimal(int(row.standard)) + weight
        return int((Decimal(int(row.cost_cents)) * weight / total).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP))
    d["premium_cost_cents"] = d.apply(premium_allocation, axis=1)
    d["standard_cost_cents"] = d.cost_cents - d.premium_cost_cents
    d["premium_revenue_cents"] = d.premium * cents(price)
    return d.drop(columns="cost")

def _add_ratios(d):
    d = d.copy()
    for name, numerator, denominator, factor in [
        ("cost_per_active_day", "cost_cents", "active", .01),
        ("cost_per_premium_day", "premium_cost_cents", "premium", .01),
        ("cost_per_standard_day", "standard_cost_cents", "standard", .01),
        ("cost_per_1000_calls", "cost_cents", "api_calls", 10),
    ]:
        d[name] = d[numerator] * factor / d[denominator].replace(0, np.nan)
    return d

def summarize(daily, granularity="Monthly"):
    """Sum numerators and denominators BEFORE dividing (never mean daily ratios)."""
    frequencies = {"Daily":"D", "Weekly":"W-SUN", "Monthly":"M"}
    if granularity not in frequencies:
        raise ValueError("Unknown granularity.")
    d = daily.assign(period=daily.day.dt.to_period(frequencies[granularity]))
    g = d.groupby("period", sort=True)
    out = g[SUM_FIELDS + ["premium_revenue_cents"]].sum().reset_index()
    out["observed_days"] = g.day.nunique().to_numpy()
    out["complete"] = out.observed_days.eq(out.period.map(
        lambda p: (p.end_time.normalize() - p.start_time).days + 1))
    out["period"] = out.period.map(lambda p: p.start_time)
    return _add_ratios(out)

def totals(daily):
    result = daily[SUM_FIELDS + ["premium_revenue_cents"]].sum().to_frame().T
    result["observed_days"] = daily.day.nunique()
    return _add_ratios(result).iloc[0]

def monthly_changes(daily):
    """Compare most recent observed complete MONTH to the preceding complete month."""
    m = summarize(daily, "Monthly")
    full = m[m.complete]
    if len(full) < 2:
        return None
    a,b = full.iloc[-2],full.iloc[-1]
    if a.period.to_period("M")+1 != b.period.to_period("M"):
        return None
    changes = {}
    for key in RATIO_FIELDS:
        old,new = a[key],b[key]
        changes[key] = (new-old)/old*100 if pd.notna(old) and old>0 and pd.notna(new) else None
    return a.period,b.period,changes

def export_table(summary, currency, providers, multiplier, price=2.50, revenue_enabled=False):
    result = summary.copy()
    for field in [x for x in result if x.endswith("_cents")]:
        result[field.removesuffix("_cents")] = result[field]/100
        result = result.drop(columns=field)
    if not revenue_enabled:
        result = result.drop(columns=["premium_revenue"], errors="ignore")
    else:
        result["premium_cloud_contribution"] = (result.premium_revenue-result.premium_cost).round(2)
        result["assumed_daily_premium_revenue_usd"] = float(price)
    result["billing_currency"] = currency
    result["selected_providers"] = ", ".join(providers)
    result["premium_relative_intensity"] = float(multiplier)
    result["telemetry_source"] = "Synthetic 2025 scenario"
    return result
