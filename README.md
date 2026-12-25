# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine

**Version 0.4.9** | Developed by Suraj Molawade

Interactive multi-cloud FinOps analytics built with Python, SQL, DuckDB, Streamlit and Plotly.

**Live project:** https://finopsflow-suraj.streamlit.app

## Dashboards

| Dashboard | What it covers |
| --- | --- |
| Executive Overview | Cloud billing KPIs, monthly and quarterly reports, period comparison, budget forecasts and reconciled cost-driver waterfall |
| Cloud Cost Analysis | Provider, resource, service, region and department drill-down, filtered exports and billing bridge |
| Unit Economics | Cost per active user, premium user and API request using modeled activity assumptions |
| Cost Allocation | Direct and shared-cost showback, allocation policies, reconciliation and user-defined budget monitoring |
| Anomaly Detection | Time-aware robust statistical screening, optional Isolation Forest, investigation and report exports |
| Cost Optimization | Cost-priority investigations, multi-service savings scenarios, annualized reductions, one-time cost and payback |

## Business insights and reporting

Each dashboard explains its currently displayed findings, recommended actions and
expected business impact. Download a standardized CSV for the current page or
combine the last successful reports from the pages visited in this session.
Every row records its date range, providers, cost basis, assumptions, warehouse
revision and generation time. Combined reports may contain different page filters;
they are not a recalculation of every dashboard under one shared filter.

## Run locally

Use a trusted Python environment with compatible dependencies (Python 3.11 or 3.12 recommended).
From the repository root:

```bash
python -m pip install -r requirements.txt
python src/build_warehouse.py
python -m streamlit run app.py --server.port 8502
```

The first launch can also initialize a missing warehouse from the original CSV.
Keep the source file at `data/FinOpsFlow_Billing.csv`. On Streamlit Community Cloud,
the entrypoint is `app.py`; the warehouse is built from the deployed source dataset if missing.

## Data and analytical limitations

- 538,856 **synthetic** multi-cloud billing records for 2025 across AWS, Azure and GCP.
- Original dataset: `data/FinOpsFlow_Billing.csv`. Ten fields cover provider, service,
  region, resource, currency, billed/effective cost, charge category and business unit.
- Signed net costs include credits. Billed minus effective cost is an accounting
  difference, not necessarily realized savings. Budget and unit-economics assumptions
  are illustrative, and anomaly flags are investigation candidates.
- Monthly cost variance uses two consecutive selected calendar months with at least
  one observation for each day and each selected provider. Reconciled contribution
  totals identify where spending changed, not why it changed. Different month lengths
  are not normalized.
- Savings scenarios use a fully selected, observed monthly baseline. They reduce only
  selected positive net provider/service groups; annualized estimates assume 12
  identical months and immediate reductions. They are not forecasts or verified savings.
- FOCUS-inspired subset; not a claim of full FOCUS compliance or actual enterprise
  cloud data. The app does not connect to live cloud billing or utilization APIs.

## Project structure

```text
app.py               # Multipage navigation and first-run warehouse startup
.streamlit/          # Theme configuration
common/              # Shared query, analytical and presentation modules
dashboards/          # Six dashboard pages
data/                # Original synthetic billing CSV; generated data subfolders
database/            # Generated local DuckDB warehouse
src/                 # Data profiling and warehouse build scripts
tests/               # Automated tests
reports/             # Validation and benchmark reports
UPDATE_*.md          # Release notes
```

## Validation

```bash
python -m unittest discover -s tests
```

If Windows App Control blocks a scikit-learn native library, the anomaly dashboard
can continue with the robust baseline. ML-specific tests report explicit skips if
the ML library cannot load; an authorized environment repair is required for full
ML validation. Do not disable security policy to run the application.

Generated warehouses, processed data, Python caches and temporary review reports
are excluded from Git by the existing ignore rules. Keep the original CSV and
application source files in the deployed branch.

## FinOps Action Center
Independent six-module review queue with session-only ownership, status, notes and CSV export. See UPDATE_v0.4.9.md.
