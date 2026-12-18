"""Monthly showback: integer-cent apportionment with explicit unmapped costs."""
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from numbers import Integral
import pandas as pd

METHODS = ("Direct cost weighted", "Equal split", "Custom weights")
MONEY = ("direct_cents", "shared_cents", "unassigned_cents", "retained_cents", "total_cents")


def _weight(value):
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError("Weights must be finite nonnegative numbers.") from None
    if not d.is_finite() or d < 0:
        raise ValueError("Weights must be finite nonnegative numbers.")
    return Fraction(d)


def split_cents(total, weights):
    """Largest remainder, sorted name tie-break; exact even for credits."""
    if not isinstance(total, Integral):
        raise ValueError("Allocation amount must be integer cents.")
    w = {k: _weight(v) for k, v in weights.items()}
    denom = sum(w.values())
    if denom == 0:
        if total:
            raise ValueError("Cannot distribute without positive weights.")
        return {k: 0 for k in w}
    parts = {k: Fraction(abs(int(total))) * v / denom for k, v in w.items()}
    result = {k: p.numerator // p.denominator for k, p in parts.items()}
    remaining = abs(int(total)) - sum(result.values())
    order = sorted(w, key=lambda k: (-(parts[k] - result[k]), k))
    for k in order[:remaining]:
        result[k] += 1
    return {k: -v if total < 0 else v for k, v in result.items()}


def classify(value):
    """Recognize documented pooling and missing-owner conventions."""
    unit = "" if pd.isna(value) else str(value).strip()
    normalized = unit.casefold()
    if normalized == "shared services":
        return "Shared pool", "Shared Services"
    if normalized in {"", "unknown", "unassigned", "unallocated", "n/a", "null", "none"}:
        return "Unassigned", "Unassigned ownership"
    return "Business unit", unit


def prepare(billing):
    """Expected monthly grouped billing: period, unit, cost_cents."""
    if not {"period", "unit", "cost_cents"}.issubset(billing):
        raise ValueError("Expected period, unit and integer cost_cents.")
    if billing.empty:
        raise ValueError("No billing records.")
    d = billing[["period", "unit", "cost_cents"]].copy()
    d["period"] = pd.to_datetime(d.period, errors="raise").dt.to_period("M").astype(str)
    if (d.period == "NaT").any():
        raise ValueError("Invalid month.")
    if not all(isinstance(c, Integral) for c in d.cost_cents):
        raise ValueError("Billing costs must be non-null integer cents.")
    labels = d.unit.map(classify)
    d["kind"] = labels.map(lambda x: x[0])
    d["unit"] = labels.map(lambda x: x[1])
    return d.groupby(["period", "kind", "unit"], as_index=False, sort=True).cost_cents.sum()


def recipients(billing):
    d = prepare(billing)
    return sorted(d.loc[d.kind.eq("Business unit"), "unit"].unique())


def allocate_months(billing, method=METHODS[0], custom_weights=None):
    """Return monthly unit detail and reconciliation; no redistribution of unknown owners."""
    if method not in METHODS:
        raise ValueError("Unsupported allocation method.")
    d = prepare(billing)
    units = sorted(d.loc[d.kind.eq("Business unit"), "unit"].unique())
    if method == "Custom weights":
        if custom_weights is None or set(custom_weights) != set(units):
            raise ValueError("Supply a weight for each named recipient.")
        for v in custom_weights.values():
            _weight(v)
    rows, audits = [], []
    for period, month in d.groupby("period", sort=True):
        direct = {r.unit: int(r.cost_cents) for r in month.itertuples() if r.kind == "Business unit"}
        shared = sum(int(v) for v in month.loc[month.kind.eq("Shared pool"), "cost_cents"])
        unassigned = sum(int(v) for v in month.loc[month.kind.eq("Unassigned"), "cost_cents"])
        has_unassigned = month.kind.eq("Unassigned").any()
        if method == "Direct cost weighted":
            weights = {u: max(0, direct.get(u, 0)) for u in units}
        elif method == "Equal split":
            weights = {u: 1 for u in units}
        else:
            weights = custom_weights
        denominator = sum(_weight(v) for v in weights.values())
        portions = split_cents(shared, weights) if denominator else {u: 0 for u in units}
        retained = shared - sum(portions.values())
        start = len(rows)

        def add(kind, unit, direct_cents=0, shared_cents=0, unassigned_cents=0, retained_cents=0, weight_share=0.0):
            rows.append(dict(period=period, kind=kind, unit=unit,
                             direct_cents=direct_cents, shared_cents=shared_cents,
                             unassigned_cents=unassigned_cents, retained_cents=retained_cents,
                             total_cents=direct_cents+shared_cents+unassigned_cents+retained_cents,
                             weight_share=weight_share))

        for u in units:
            add("Business unit", u, direct.get(u, 0), portions[u],
                weight_share=float(_weight(weights[u])/denominator) if denominator else 0.0)
        if has_unassigned:
            add("Unassigned", "Unassigned ownership", unassigned_cents=unassigned)
        if retained or (not units and month.kind.eq("Shared pool").any()):
            add("Retained shared", "Shared Services (retained)", retained_cents=retained)
        source = sum(int(v) for v in month.cost_cents)
        reported = sum(r["total_cents"] for r in rows[start:])
        variance = reported - source
        if variance:
            raise ArithmeticError("Allocation failed to reconcile.")
        audits.append(dict(period=period, source_cents=source, direct_cents=sum(direct.values()),
                           shared_pool_cents=shared, shared_distributed_cents=sum(portions.values()),
                           unassigned_cents=unassigned, retained_cents=retained,
                           reported_cents=reported, variance_cents=variance,
                           status="Retained shared pool" if retained else "Reconciled"))
    return pd.DataFrame(rows), pd.DataFrame(audits)


def summarize(detail):
    return (detail.groupby(["kind", "unit"], as_index=False)[list(MONEY)].sum()
            .sort_values(["total_cents", "unit"], ascending=[False, True]).reset_index(drop=True))


def display_amounts(frame):
    """Convert only for presentation; all arithmetic above stays in cents."""
    out = frame.copy()
    for name in frame.columns:
        if name.endswith("_cents"):
            out[name.removesuffix("_cents")] = frame[name] / 100
            out = out.drop(columns=name)
    return out


def export(frame, currency, method, basis, start, end, providers, custom_weights=None):
    """CSV-ready audit data: retain cents and render exact two-decimal amounts."""
    import json
    out = frame.copy()
    for name in frame.columns:
        if name.endswith("_cents"):
            out[name.removesuffix("_cents")] = frame[name].map(
                lambda v: f"{Decimal(int(v))/100:.2f}")
    out["currency"] = currency
    out["allocation_method"] = method
    out["cost_basis"] = basis
    out["selection_start"] = str(start)
    out["selection_end"] = str(end)
    out["providers"] = ", ".join(providers)
    out["custom_weights"] = json.dumps(custom_weights, sort_keys=True) if custom_weights is not None else ""
    return out
