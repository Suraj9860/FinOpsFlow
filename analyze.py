"""FinOpsFlow - Cloud Cost Intelligence & Unit Economics

Reproducible analysis engine. Reads the raw billing export, cleans and
validates it, then emits a compact aggregate file (data/summary.json) that
the dashboard renders, plus a cost-optimization model.

Run:  python analyze.py  (from the project root, CSV in the default path or
as the first CLI argument).
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_CSV = r"C:/Users/V.NAGA PHANENDRA/Downloads/.csv/FinOpsFlow_Billing.csv"
OUT = ROOT / "data" / "summary.json"

# Column positions (1-based, matches header):
# 1 ChargePeriodStart, 2 ProviderName, 3 ServiceName, 4 RegionName,
# 5 ResourceId, 6 BillingCurrency, 7 BilledCost, 8 EffectiveCost,
# 9 ChargeCategory, 10 BusinessUnit

# ---- Cost-optimization heuristics (documented assumptions) ------------------
# Classify services so the model can attach a savings lever to each.
SERVICE_CLASS = {}
for s in ("EC2", "Virtual Machines", "Compute Engine", "Lambda", "Functions", "Cloud Run"):
    SERVICE_CLASS[s] = "compute"
for s in ("S3", "Cloud Storage", "Blob Storage"):
    SERVICE_CLASS[s] = "storage"
for s in ("RDS", "Azure SQL", "Cloud SQL"):
    SERVICE_CLASS[s] = "database"
for s in ("CloudFront", "Virtual Network"):
    SERVICE_CLASS[s] = "network"
for s in ("BigQuery",):
    SERVICE_CLASS[s] = "data"

# Assumed savings rates (finops best-practice levers)
LEVER = {
    "compute":  {"label": "Reserved / Savings Plans + rightsizing", "rate": 0.30},
    "storage":  {"label": "Lifecycle tiering to cold storage",       "rate": 0.20},
    "database": {"label": "Reserved capacity + instance rightsizing","rate": 0.18},
    "network":  {"label": "Caching + egress deduplication",         "rate": 0.12},
    "data":     {"label": "Query cost governance + partitioning",   "rate": 0.15},
}


def r2(x: float) -> float:
    return round(x + 1e-9, 2)


def analyze(csv_path: str) -> dict:
    billed = eff = 0.0
    credits = 0.0

    monthly = defaultdict(float)
    pm = defaultdict(lambda: defaultdict(float))          # provider -> month -> billed
    provider = defaultdict(float)
    service = defaultdict(lambda: [0.0, 0.0, ""])         # name -> [billed, eff, provider]
    region = defaultdict(float)
    bu = defaultdict(float)
    category = defaultdict(float)

    currencies = set()
    resources = set()
    rows = 0
    bad = 0
    months = set()

    with open(csv_path, newline="") as f:
        rd = csv.reader(f)
        next(rd)  # header
        for row in rd:
            if len(row) < 10:
                continue
            try:
                b = float(row[6])
                e = float(row[7])
            except ValueError:
                bad += 1
                continue
            rows += 1
            prov, svc, reg = row[1].strip(), row[2].strip(), row[3].strip()
            cur, resid = row[5].strip(), row[4].strip()
            m = row[0][:7]
            monthly[m] += b
            pm[prov][m] += b
            provider[prov] += b
            service[svc][0] += b
            service[svc][1] += e
            service[svc][2] = prov
            region[reg] += b
            bu[row[9].strip()] += b
            category[row[8].strip()] += b
            currencies.add(cur)
            resources.add(resid)
            months.add(m)
            billed += b
            eff += e
            if b < 0:
                credits += -b

    months_sorted = sorted(months)

    # ---- by provider ----
    provider_out = []
    for p, b in sorted(provider.items(), key=lambda x: -x[1]):
        provider_out.append({
            "name": p,
            "billed": r2(b),
            "share": round(100 * b / billed, 1),
        })

    # ---- by service ----
    service_out = []
    for s, (b, e, p) in sorted(service.items(), key=lambda x: -x[1][0]):
        service_out.append({
            "name": s,
            "provider": p,
            "class": SERVICE_CLASS.get(s, "other"),
            "billed": r2(b),
            "effective": r2(e),
            "share": round(100 * b / billed, 1),
            "discountPct": round(100 * (b - e) / b, 1) if b else 0.0,
        })

    # ---- by region / bu / category ----
    def dist(d):
        return [{"name": k, "billed": r2(v), "share": round(100 * v / billed, 1)}
                for k, v in sorted(d.items(), key=lambda x: -x[1])]

    # ---- monthly + provider series ----
    monthly_out = []
    for m in months_sorted:
        monthly_out.append({
            "month": m,
            "billed": r2(monthly.get(m, 0.0)),
            "providers": {p: r2(pm[p].get(m, 0.0)) for p in sorted(pm)},
        })

    # ---- anomalies: month vs trailing-3-month mean ----
    anomalies = []
    vals = [monthly.get(m, 0.0) for m in months_sorted]
    for i, v in enumerate(vals):
        if i >= 3:
            prior = vals[i - 3:i]
            mean = sum(prior) / 3
            std = math.sqrt(sum((x - mean) ** 2 for x in prior) / 3) or 1.0
            z = (v - mean) / std
            pct = 100 * (v - monthly[months_sorted[i - 1]]) / monthly[months_sorted[i - 1]]
            anomalies.append({"month": months_sorted[i], "z": round(z, 2),
                              "momPct": round(pct, 1)})
    anomalies = [a for a in anomalies if abs(a["z"]) > 1.0]

    # ---- cost optimization model ----
    class_spend = defaultdict(float)
    for s, (b, e, p) in service.items():
        class_spend[SERVICE_CLASS.get(s, "other")] += b

    levers = []
    total_potential = 0.0
    for cls in ("compute", "database", "storage", "network", "data"):
        base = class_spend.get(cls, 0.0)
        if base <= 0:
            continue
        rate = LEVER[cls]["rate"]
        sav = base * rate
        total_potential += sav
        levers.append({
            "class": cls,
            "lever": LEVER[cls]["label"],
            "baseSpend": r2(base),
            "rate": rate,
            "estimatedSavings": r2(sav),
            "shareOfSpend": round(100 * base / billed, 1),
        })
    levers.sort(key=lambda x: -x["estimatedSavings"])

    # realized savings already in the data
    realized_discount = billed - eff
    net_potential = total_potential + credits

    # ---- unit economics (cost per business-unit) ----
    unit_econ = []
    for k, v in sorted(bu.items(), key=lambda x: -x[1]):
        unit_econ.append({"name": k, "cost": r2(v), "share": round(100 * v / billed, 1)})

    discount_pct = round(100 * (billed - eff) / billed, 1) if billed else 0.0

    summary = {
        "meta": {
            "currency": "/".join(sorted(currencies)),
            "inrRate": 83.5,
            "period": f"{months_sorted[0]} .. {months_sorted[-1]}",
            "months": len(months_sorted),
            "rows": rows,
            "droppedRows": bad,
            "uniqueResources": len(resources),
            "source": str(csv_path),
        },
        "totals": {
            "billed": r2(billed),
            "effective": r2(eff),
            "realizedDiscount": r2(realized_discount),
            "discountPct": discount_pct,
            "credits": r2(credits),
            "avgMonthly": r2(billed / len(months_sorted)),
            "momGrowth": round(100 * (vals[-1] - vals[0]) / vals[0], 1),
        },
        "byProvider": provider_out,
        "byService": service_out,
        "byRegion": dist(region),
        "byBusinessUnit": unit_econ,
        "byCategory": dist(category),
        "monthly": monthly_out,
        "anomalies": anomalies,
        "optimization": {
            "levers": levers,
            "totalPotential": r2(total_potential),
            "netWithCredits": r2(net_potential),
            "pctOfBilled": round(100 * total_potential / billed, 1),
            "assumptions": {k: {"rate": v["rate"], "label": v["label"]}
                            for k, v in LEVER.items()},
        },
        "dataQuality": {
            "currencies": sorted(currencies),
            "negativeCharges": credits > 0,
            "creditsValue": r2(credits),
            "droppedRows": bad,
            "rowCount": rows,
        },
    }
    return summary


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CSV
    if not Path(src).exists():
        sys.exit(f"CSV not found: {src}\nPut it there or pass the path as an argument.")
    data = analyze(src)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=2))
    js = ROOT / "data" / "dashboard_data.js"
    js.write_text("window.FINOPS_DATA = " + json.dumps(data) + ";\n")
    t = data["totals"]
    o = data["optimization"]
    print(f"Analyzed {data['meta']['rows']:,} rows  ({data['meta']['period']})")
    print(f"  Billed ${t['billed']:,.0f}  | Effective ${t['effective']:,.0f}  "
          f"| realized discount {t['discountPct']}%")
    print(f"  Total optimization potential: ${o['totalPotential']:,.0f} "
          f"({o['pctOfBilled']}% of spend) across {len(o['levers'])} levers")
    print(f"  Wrote {OUT}")


if __name__ == "__main__":
    main()
