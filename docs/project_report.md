# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine

**Intern:** V. Naga Phanendra · **Role:** Data Associate L1 (Data Analytics)
**Mentor:** Infotact Solutions · **Period:** Dec 2025 → Jan 2026
**Source data:** `FinOpsFlow_Billing.csv` — 538,856 charge lines, Jan–Dec 2025, USD

---

## 1. Objective

Analyze a multi-cloud billing export to (a) understand where cost is going,
(b) detect anomalies and waste, and (c) produce a prioritized, quantified
cost-optimization plan plus per-business-unit cost allocation for unit economics.

## 2. Data Understanding & Validation

| Column | Meaning | Check performed |
|---|---|---|
| ChargePeriodStart | Charge date (daily) | 12 full months, no gaps |
| ProviderName | AWS / GCP / Azure | 3 distinct values, no nulls |
| ServiceName | Product (EC2, RDS, S3…) | 15 services mapped to cost classes |
| RegionName | 4 regions | — |
| ResourceId | ~54K unique resources | — |
| BilledCost / EffectiveCost | List vs. after-discount | Effective ≤ Billed on all usage lines |
| ChargeCategory | Usage / Credit | Credits = negative lines, netted |
| BusinessUnit | 5 cost centers | Balanced allocation (18.7–21.3% each) |

**Result:** 0 rows dropped, single currency (USD), data quality clean.
Negative "Credit" lines (≈ $36.4K) are provider credits, not errors.

## 3. Headline Findings

| Metric | Value |
|---|---|
| Total billed (FY) | **$11,835,615** |
| Total effective (after discounts) | **$11,438,557** |
| Realized discount captured | **3.4%** ($397,058) |
| Average monthly spend | $986,301 |
| Jan → Dec growth | **+41.3%** (no single-month spike; steady climb) |
| Provider mix | Azure 34.0% · AWS 33.5% · GCP 32.4% |
| Top services | Virtual Machines 14.1%, EC2 14.0%, Compute Engine 13.7% (compute class incl. serverless = 48.2% of spend) |
| Cost anomalies | None above 1σ — growth is structural, not spike-driven |

**Insight 1 — Compute is the biggest bill.** The compute class (VMs + serverless: EC2, Virtual Machines, Compute Engine, Lambda, Functions, Cloud Run) is 48.2% of total spend and the class with the strongest discount capture (8% on VMs vs. 0% on databases/network). This is where rightsizing and reserved capacity pay back fastest.

**Insight 2 — Balanced multi-cloud = fragmented savings programs.** With ~⅓ on each cloud, no single reserved-pricing program covers the bill; savings plans must be negotiated per provider, which explains why realized discount (3.4%) trails the potential (below).

**Insight 3 — Databases have zero discount capture.** RDS, Azure SQL and Cloud SQL (~27% of spend) carry no committed-use discount in the data — a clear gap for reserved-capacity coverage.

## 4. Cost-Optimization Model

Levers = service-class spend × assumed savings rate (planning assumptions, to be validated with provider pricing):

| Lever | Class spend | Rate | Annual potential |
|---|---|---|---|
| Reserved/Savings Plans + rightsizing | $5,706,095 (compute, 48.2%) | 30% | **$1,711,828** |
| Reserved DB capacity + resize | $3,231,851 (database, 27.3%) | 18% | **$581,733** |
| Storage lifecycle tiering | $1,134,666 (storage, 9.6%) | 20% | **$226,933** |
| Egress caching + dedup | $1,187,638 (network, 10.0%) | 12% | **$142,517** |
| Query governance + partitioning | $575,365 (data/BigQuery, 4.9%) | 15% | **$86,305** |
| **Total levers** | | | **$2,749,316** |
| + Provider credits (realized) | | | **$36,361** |
| **Net addressable** | | | **$2,785,677** |

≈ **23.2% of FY spend** is recoverable through levers alone. Recommended sequence:
1. **Q1:** Compute reserved capacity (AWS Savings Plans, Azure Reserved VMs, GCP CUDs) → largest, fastest payback.
2. **Q1:** Database reserved-instance coverage for RDS/Azure SQL/Cloud SQL.
3. **Q2:** Storage lifecycle policies (IA/Archive tiers) and BigQuery slot governance.

## 5. Unit Economics Output

| Business unit | FY cost | Run-rate /mo | Optimizable* |
|---|---|---|---|
| Engineering | $2,519,983 | $209,999 | $584,636 |
| Analytics | $2,396,832 | $199,736 | $556,065 |
| Shared Services | $2,370,807 | $197,567 | $550,027 |
| Operations | $2,338,633 | $194,886 | $542,563 |
| Product | $2,209,361 | $184,113 | $512,572 |

*Blended 23.2% lever rate. These feed margin models (cost per deal / per account) for the CRM side of the business.

## 6. Platform Architecture — how the team's modules merge

FinOpsFlow is built as a **platform shell + modules** so each teammate's
work joins one dashboard without touching the others' code:

```
        Shell (app.js) — sidebar · KPI strip · Unit Economics join
   ┌──────────────┬──────────────────┬────────────────────┐
modules/finops.js modules/deals.js   modules/analytics.js
   (this report's  (CRM teammate,     (Analytics teammate,
    data pipeline)  sample fixture)    sample fixture)
```

- Each module = one `modules/*.js` that calls `FinOps.register({...})`
  (its views + KPI tiles) and one `data/*.js` that sets a
  `window.<NAME>_DATA` object. The shell auto-builds navigation, the shared
  KPI strip and the cross-module **Unit Economics** join from the registry.
- **Join key: BusinessUnit** — all modules use the same five names as the
  billing CSV (Engineering, Analytics, Shared Services, Operations,
  Product) plus a common FY2025 monthly period.
- The platform **Unit Economics** view multiplies FinOps cost/mo × CRM
  deals/mo × avg deal value per unit → **cost/deal, margin/deal, margin %**
  and applies the FinOps savings rate as savings/deal.
- CRM and Analytics currently run on clearly-labelled **sample fixtures**
  (`sample: true`) so the join demonstrates itself before their exports land.
  Full contract + 30-line plug-in example: `docs/integration-guide.md`.

## 7. Deliverables & How to Run

| File | What it is |
|---|---|
| `analyze.py` | Reproducible analysis + optimization model (pure stdlib) |
| `data/summary.json` | Generated aggregates (regenerable) |
| `data/dashboard_data.js` | Browser-loadable copy of the aggregates |
| `index.html` / `styles.css` / `app.js` | App shell (zero dependencies, offline) |
| `modules/finops.js` | Your module's six views, registered into the shell |
| `modules/deals.js`, `modules/analytics.js` | Teammate module stubs |
| `modules/upload.js` | In-browser CSV import: validator + analyzer, rebuilds all views |
| `data/deals.js`, `data/analytics.js` | Sample fixtures (replace with real exports) |
| `docs/integration-guide.md` | How the team merges everything |
| `docs/project_report.md` | This report |

```
python -I analyze.py        # regenerate data from the CSV
start index.html            # open the dashboard (or: python -m http.server)
```

**Views:** Home (shared KPI strip + cost-vs-revenue) · **Unit Economics
(join)** · Cost Overview · Providers · Services · Optimization (levers) ·
Unit Economics (cost) · Data Quality · Deals · Account Analytics.

## 8. Limitations

Savings rates are planning assumptions, not provider-quoted prices;
committed-use eligibility per instance/region was not present in the data;
credit lines are excluded from lever math except as a net benefit.
