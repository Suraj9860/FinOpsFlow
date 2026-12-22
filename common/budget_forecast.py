"""Calendar-aware planning from observed daily net billing totals."""
from calendar import monthrange
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import math

CENT = Decimal("0.01")


def month_start(day):
    return day.replace(day=1)


def next_month(day):
    return date(day.year + (day.month == 12), day.month % 12 + 1, 1)


def money_round(value):
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def complete_months(rows, start, end):
    """One (date, cost) per observed day. Return only fully observed months."""
    if start > end:
        raise ValueError("Start must be before or equal to end.")
    groups = {}
    seen = set()
    for day, raw_cost in rows:
        if not start <= day <= end:
            continue
        if day in seen:
            raise ValueError("Expected unique daily totals.")
        seen.add(day)
        cost = Decimal(str(raw_cost))
        if not cost.is_finite():
            raise ValueError("Daily costs must be finite.")
        groups.setdefault(month_start(day), []).append(cost)
    return [(month, money_round(sum(values))) for month, values in sorted(groups.items())
            if len(values) == monthrange(month.year, month.month)[1]]


def latest_consecutive(months):
    """Use the most recent uninterrupted run; never bridge a missing month."""
    tail = []
    for month, total in months:
        if tail and next_month(tail[-1][0]) != month:
            tail = []
        tail.append((month, total))
    return tail


def forecast(months, horizon=3, method="average", adjustment=0):
    """Forecast signed net cost from the latest three or six observed months."""
    if not isinstance(horizon, int) or not 1 <= horizon <= 6:
        raise ValueError("Horizon must be 1–6 months.")
    if method not in ("average", "trend"):
        raise ValueError("Unknown forecast method.")
    if not math.isfinite(float(adjustment)) or not -50 <= adjustment <= 50:
        raise ValueError("Adjustment must be between -50 and +50 percent.")
    tail = latest_consecutive(months)
    required = 3 if method == "average" else 6
    if len(tail) < required:
        return []
    values = [Decimal(str(total)) for _, total in tail[-required:]]
    mean = sum(values) / required
    # Least-squares linear regression over equally spaced months, using Decimal.
    slope = Decimal(0)
    if method == "trend":
        xbar = Decimal(required - 1) / 2
        slope = (sum((Decimal(i)-xbar)*(v-mean) for i,v in enumerate(values))
                 / sum((Decimal(i)-xbar)**2 for i in range(required)))
    factor = Decimal(1) + Decimal(str(adjustment)) / 100
    month = tail[-1][0]
    result = []
    for step in range(1, horizon + 1):
        month = next_month(month)
        base = mean if method == "average" else mean + slope*(Decimal(required-1+step)-xbar)
        result.append((month, money_round(base*factor)))
    return result


def backtest(months, method):
    """One-step-ahead MAE on observed, consecutive months; no future leakage."""
    errors = []
    for i in range(1, len(months)):
        pred = forecast(months[:i], horizon=1, method=method)
        if pred and pred[0][0] == months[i][0]:
            errors.append(abs(pred[0][1] - months[i][1]))
    return (money_round(sum(errors)/len(errors)), len(errors)) if errors else (None, 0)


def budget_rows(projected, budget):
    """Positive variance means projected cost is above the chosen budget."""
    budget = Decimal(str(budget))
    if not budget.is_finite() or budget <= 0:
        raise ValueError("Budget must be a positive finite amount.")
    budget = money_round(budget)
    if budget <= 0:
        raise ValueError("Budget must be at least one cent.")
    return [(month, cost, budget, money_round(cost-budget),
             "Over budget" if cost > budget else "Within budget")
            for month, cost in projected]
