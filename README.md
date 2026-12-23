# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine

Infotact Solutions internship deliverable (Data Analytics).
Role focus: **cost optimization** on the multi-cloud billing export.

The project is a **platform shell + modules**, so every teammate's dashboard
merges into one app without touching each other's code.

```
index.html                app shell (sidebar, topbar, KPI strip)
styles.css                shared styles
app.js                    shell: module registry, routing, chart helpers,
                          + 2 platform views (Home snapshot, Unit Economics join)
modules/
  finops.js               YOUR module: Overview, Providers, Services,
                          Optimization, Unit Economics (cost), Data Quality
  deals.js                CRM teammate's module  (stub + sample data)
  analytics.js            Analytics teammate's module (stub + sample data)
  upload.js               Data Pipeline: import any CSV in-browser and rebuild
                          all FinOps views (validator + analyzer + sample gen)
data/
  FinOpsFlow_Billing.csv  raw source (538,856 lines, FY2025)
  dashboard_data.js       generated FinOps aggregates (from analyze.py)
  deals.js                CRM sample fixture  → replace with real export
  analytics.js            Analytics sample fixture → replace with real export
analyze.py                analysis + optimization model (Python, stdlib)
docs/project_report.md    written report
docs/integration-guide.md how teammates plug their modules in
```

## Run it

```powershell
python -I analyze.py        # regenerate data/dashboard_data.js from the CSV
start index.html            # open the dashboard (or: python -m http.server)
```

## Views

| View | Owner | Status |
|---|---|---|
| Home · Snapshot | platform | shared KPI strip + cost-vs-revenue chart |
| **Unit Economics** | platform | cross-module join: cost/deal, margin/deal per unit |
| Cost Overview / Providers / Services / Optimization / Data Quality | FinOps (you) | live from `analyze.py` |
| Deals | CRM teammate | **sample fixture** — replace `data/deals.js` |
| Account Analytics | Analytics teammate | **sample fixture** — replace `data/analytics.js` |
| **Upload CSV** | Data Pipeline | browse/drag a billing CSV → rebuilds every FinOps chart + the optimization model **in the browser**; or load a built-in sample |

## Headline numbers (FinOps side)

$11.84M billed FY2025 · 3.4% discount realized · $36.4K credits ·
+41% Jan→Dec · **$2.75M (23.2%) optimization potential across 5 levers.**

## Currency (USD ⇄ INR)

The top bar has a **$ USD / ₹ INR** toggle that converts every figure in the
dashboard — KPIs, tables, chart axes, tooltips and the savings chip — between
USD and Indian Rupees (rate 83.5/₹, overridable via `window.INR_RATE`).
Uploaded data and the generated data both support it.

## Connecting your teammates

Read **`docs/integration-guide.md`**. In one line: each teammate ships
`modules/<name>.js` (registers views + KPIs) and `data/<name>.js`
(sets `window.<NAME>_DATA`). The join key is **BusinessUnit** — all modules
use the same five names as the billing CSV. The shell wires up the sidebar,
the KPI strip and the Unit Economics join automatically.
