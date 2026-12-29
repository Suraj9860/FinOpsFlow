"""Data-anchored billing-period presets and guarded comparable-period arithmetic.

No Streamlit/warehouse dependency: the date and coverage rules are unit-testable.
"""
from datetime import date, timedelta
from math import isfinite

PRESETS = ("All available data", "Last 7 days", "Last 30 days", "Last 90 days",
           "Latest month", "Latest quarter", "Latest year", "Custom dates")
_TRAILING = {"Last 7 days": 7, "Last 30 days": 30, "Last 90 days": 90}


def preset_range(preset: str, earliest: date, latest: date):
    """Inclusive dates, anchored to the latest available billing day, not today."""
    if earliest > latest:
        raise ValueError("Invalid billing date bounds")
    if preset == "All available data":
        start = earliest
    elif preset in _TRAILING:
        start = latest - timedelta(days=_TRAILING[preset]-1)
    elif preset == "Latest month":
        start = latest.replace(day=1)
    elif preset == "Latest quarter":
        start = latest.replace(month=1+3*((latest.month-1)//3), day=1)
    elif preset == "Latest year":
        start = latest.replace(month=1, day=1)
    else:
        raise ValueError("Custom dates must be selected manually")
    return max(start, earliest), latest


def previous_dates(start: date, end: date):
    """The immediately preceding equally long inclusive calendar-day period."""
    if start > end:
        raise ValueError("Invalid selected date range")
    return start - timedelta(days=(end-start).days+1), start-timedelta(days=1)


def comparison_params(params):
    """Keep currency and all provider/drill parameters, replace only dates."""
    if len(params) < 4:
        raise ValueError("Expected currency, two dates and provider(s)")
    prior_start, prior_end = previous_dates(params[1], params[2])
    return (params[0], prior_start, prior_end, *params[3:])


def change_percent(current, previous):
    """Signed percentage change. Nonpositive/invalid baselines have no valid %."""
    if current is None or previous is None:
        return None
    try:
        a, b = float(current), float(previous)
    except (TypeError, ValueError, OverflowError):
        return None
    if not isfinite(a) or not isfinite(b) or b <= 0:
        return None
    result = (a-b)/b*100
    return result if isfinite(result) else None


def complete_provider_coverage(rows, providers, days):
    """Every provider must have billing observations on every day.

    Rows are (provider name, distinct observed calendar days), from scoped SQL.
    Absence is not evidence of zero cost. This rule establishes daily observation
    coverage only; it cannot establish source-system ingestion completeness.
    """
    if days <= 0 or not providers:
        return False
    observed = dict(rows)
    return all(observed.get(p) == days for p in providers)


def period_label(start, end):
    return f"{start:%d %b %Y} – {end:%d %b %Y}"


def resolve_dates(preset, dates, earliest, latest):
    """Keep incomplete manual input as incomplete; clamp dates when scope changes."""
    if preset != "Custom dates":
        return preset_range(preset, earliest, latest)
    return tuple(max(earliest, min(latest, day)) for day in dates)


def reset_state(state, tag, currencies, default_currency):
    """Global reset retains active dataset, theme, scenarios and saved actions."""
    state["currency050_"+tag] = default_currency
    for currency in currencies:
        state.pop("providers050_"+tag+currency, None)
        state.pop("dates052_"+tag+"_"+currency, None)
        state.pop("preset052_"+tag+"_"+currency, None)
    for dim in ("ServiceName", "RegionName", "BusinessUnit", "ResourceId"):
        state.pop("drill_"+dim, None)
