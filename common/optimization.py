"""FinOpsFlow cost-optimization model.

Pure-Pandas module shared by the Cost Optimization dashboard and tests.
Operates on a billing DataFrame with the team schema:
  ChargePeriodStart, ProviderName, ServiceName, RegionName, ResourceId,
  BillingCurrency, BilledCost, EffectiveCost, ChargeCategory, BusinessUnit

All money figures stay in the frame's BillingCurrency. Rates are
planning assumptions for unit-economics modelling, not provider quotes.
"""
from __future__ import annotations

import pandas as pd

# Map each known service to a cost class so a savings lever can be attached.
SERVICE_CLASS = {
    "EC2": "compute",
    "Virtual Machines": "compute",
    "Compute Engine": "compute",
    "Lambda": "compute",
    "Functions": "compute",
    "Cloud Run": "compute",
    "S3": "storage",
    "Cloud Storage": "storage",
    "Blob Storage": "storage",
    "RDS": "database",
    "Azure SQL": "database",
    "Cloud SQL": "database",
    "CloudFront": "network",
    "Virtual Network": "network",
    "BigQuery": "data",
}

# Assumed savings rates per lever (documented in reports/cost_optimization.md).
LEVER = {
    "compute":  {"label": "Reserved / Savings Plans + rightsizing", "rate": 0.30},
    "storage":  {"label": "Lifecycle tiering to cold storage",       "rate": 0.20},
    "database": {"label": "Reserved capacity + instance rightsizing", "rate": 0.18},
    "data":     {"label": "Query cost governance + partitioning",   "rate": 0.15},
    "network":  {"label": "Caching + egress deduplication",         "rate": 0.12},
}
LEVER_ORDER = ["compute", "database", "storage", "data", "network"]
LEVER_COLUMNS = [
    "class", "lever", "base_spend", "rate", "estimated_savings", "share_of_spend",
]


def classify_services(df: pd.DataFrame) -> pd.DataFrame:
    """Return df with a ServiceClass column (unknown services -> 'other')."""
    out = df.copy()
    out["ServiceClass"] = out["ServiceName"].map(SERVICE_CLASS).fillna("other")
    return out


def service_mix(df: pd.DataFrame) -> pd.DataFrame:
    """Billed cost per service, with class + discount capture."""
    d = classify_services(df)
    g = d.groupby(["ServiceName", "ServiceClass", "ProviderName"], as_index=False).agg(
        billed=("BilledCost", "sum"),
        effective=("EffectiveCost", "sum"),
    )
    g["share"] = g.billed / g.billed.sum() * 100
    g["discount_pct"] = (g.billed - g.effective) / g.billed * 100
    return g.sort_values("billed", ascending=False).reset_index(drop=True)


def levers(df: pd.DataFrame) -> pd.DataFrame:
    """Savings levers sized from the service-class spend mix.

    One row per class with spend, base spend, assumed rate and estimated
    annual savings, ordered by estimated savings (largest first).
    """
    d = classify_services(df)
    base = d.groupby("ServiceClass").BilledCost.sum()
    total = d.BilledCost.sum() or 1
    rows = []
    for cls in LEVER_ORDER:
        b = float(base.get(cls, 0.0))
        if b <= 0:
            continue
        rate = LEVER[cls]["rate"]
        rows.append({
            "class": cls,
            "lever": LEVER[cls]["label"],
            "base_spend": b,
            "rate": rate,
            "estimated_savings": b * rate,
            "share_of_spend": b / total * 100,
        })
    out = pd.DataFrame(rows, columns=LEVER_COLUMNS)
    out = out.sort_values("estimated_savings", ascending=False).reset_index(drop=True)
    return out


def optimization_summary(df: pd.DataFrame) -> dict:
    """Headline totals for the cost-optimization KPIs."""
    billed = float(df.BilledCost.sum())
    effective = float(df.EffectiveCost.sum())
    lev = levers(df)
    potential = float(lev.estimated_savings.sum()) if len(lev) else 0.0
    credits = float(-df.loc[df.BilledCost < 0, "BilledCost"].sum())
    return {
        "billed": billed,
        "effective": effective,
        "realized_discount": billed - effective,
        "discount_pct": (billed - effective) / billed * 100 if billed else 0.0,
        "credits": credits,
        "potential": potential,
        "potential_pct": potential / billed * 100 if billed else 0.0,
        "net_with_credits": potential + credits,
        "levers": lev,
    }


def unit_economics(df: pd.DataFrame) -> pd.DataFrame:
    """Cost allocation per BusinessUnit with a blended-savings estimate."""
    s = optimization_summary(df)
    d = df.groupby("BusinessUnit", as_index=False).agg(
        cost=("BilledCost", "sum"),
        effective=("EffectiveCost", "sum"),
        resources=("ResourceId", "nunique"),
    )
    d["share"] = d.cost / d.cost.sum() * 100 if len(d) else 0
    d["run_rate_mo"] = d.cost / 12
    d["optimizable"] = d.cost * (s["potential_pct"] / 100)
    return d.sort_values("cost", ascending=False).reset_index(drop=True)


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Per-provider monthly billed totals (long form for stacked charts)."""
    d = df.copy()
    d["Month"] = pd.to_datetime(d.ChargePeriodStart, errors="coerce").dt.to_period("M").astype(str)
    out = d.groupby(["Month", "ProviderName"], as_index=False).BilledCost.sum()
    out = out.sort_values(["Month", "ProviderName"])
    return out


def anomalies(df: pd.DataFrame, z_threshold: float = 1.0) -> pd.DataFrame:
    """Monthly billed totals with a trailing 3-month anomaly flag.

    A month is an anomaly when it breaks z_threshold sigma above the mean of
    the three months before it. Early months (no full trailing window) have
    NaN z and anomaly=False.
    """
    d = df.copy()
    d["Month"] = pd.to_datetime(d.ChargePeriodStart, errors="coerce").dt.to_period("M").astype(str)
    m = d.groupby("Month").BilledCost.sum().sort_index()

    rows = []
    for i, (month, billed) in enumerate(m.items()):
        prior = list(m.iloc[i - 3:i].values)
        if len(prior) == 3:
            mean = sum(prior) / 3
            var = sum((x - mean) ** 2 for x in prior) / 3
            std = var ** 0.5
            z = (billed - mean) / std if std else 0.0
        else:
            mean, z = None, None
        prev = m.iloc[i - 1] if i > 0 else None
        rows.append({
            "Month": month,
            "billed": float(billed),
            "mom_pct": float((billed - prev) / prev * 100) if prev else None,
            "mean3": mean,
            "z": z,
            "anomaly": bool(z is not None and z > z_threshold),
        })
    return pd.DataFrame(rows).sort_values("Month").reset_index(drop=True)


def provider_mix(df: pd.DataFrame) -> pd.DataFrame:
    return (df.groupby("ProviderName").BilledCost.sum()
            .rename("billed").reset_index()
            .sort_values("billed", ascending=False))
