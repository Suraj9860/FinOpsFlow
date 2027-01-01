# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine

**Version 0.5.4** | Developed by Suraj Molawade

Interactive multi-cloud FinOps analytics built with Python, SQL, DuckDB, Streamlit and Plotly.

**Live project:** https://finopsflow-suraj.streamlit.app

## Dashboards

| Dashboard | What it covers |
| --- | --- |
| Executive Overview | Executive portfolio cards, cloud spend and provider charts, business insights, monthly and quarterly reports, period comparison, budget forecasts and reconciled cost-driver waterfall |
| Cloud Cost Analysis | Provider, resource, service, region and department drill-down, filtered exports, billing bridge and Billing Data Hub (CSV/Parquet) |
| Unit Economics | Cost per active user, premium user and API request using modeled activity assumptions |
| Cost Allocation | Direct and shared-cost showback, allocation policies, reconciliation and user-defined budget monitoring |
| Anomaly Detection | Time-aware robust statistical screening, optional Isolation Forest, investigation and report exports |
| Cost Optimization | Cost-priority investigations, multi-service savings scenarios, annualized reductions, one-time cost, payback and integrated FinOps Action Center |

## Smart billing filters & period comparisons

Choose all data, trailing 7/30/90 billing days, the latest observed month,
quarter or year, or a custom date range. Presets are anchored to the latest
observed billing date within the selected dataset, currency and providers, not
the present calendar date. The same billing scope follows every dashboard.
The filter popover keeps the dashboard layout in place; short spend selections
use daily chart buckets and Auto unit-economics trends adapt to the range.
Reset billing filters restores all providers, the default currency and full
available date range; it also clears resource drill-downs without deleting
the active dataset, appearance settings or saved actions.

Applicable KPI cards compare the selected window against the immediately
preceding equal-length calendar-day window using the same currency, providers,
cost basis, drill-down and relevant model settings. A percentage is displayed
only when both periods have daily observations for the scoped providers and
the prior value is positive and finite. Anomaly screening additionally needs
each day evaluated under the same policy. This coverage rule cannot verify
that a source export contains every intended charge. Directional labels show
change, not a verified savings outcome. Modeled scenarios and other incompatible
or nonpositive-baseline metrics are not given misleading percentages.

## Interactive analytics and performance

- In Executive Overview, select **Provider comparison** beside Spend and Forecast.
  Compare up to eight providers from the global billing selection, switch between
  effective and billed cost, and export observed time buckets. The trend uses daily,
  monthly or yearly buckets based on the selected range. Missing observations stay
  blank, signed amounts include credits and the hover details identify observed
  days versus selected days. The portfolio KPIs and provider distribution retain
  the full global scope; the comparison is an additional scoped analytical view.
- In Cloud Cost Analysis, the **Interactive Cost Explorer** ranks providers,
  services, regions, departments, resources and charge categories by highest net
  cost, absolute net cost or lowest net cost. Choose a top-category bar or use the
  category menu to examine its provider/service or provider/region breakdown and
  download the detailed CSV. The explorer honors existing resource filters and
  does not change the portfolio scope. Investigations are not confirmed savings.
- Only the active explorer dimension is queried and plotted; changing explorer
  widgets reruns its Streamlit fragment instead of the entire dashboard. Report
  and explorer exports avoid unnecessary dashboard reruns. The synthetic data
  query cache has a bounded size; imported billing queries remain session-isolated.
  No new dependencies or dashboard pages are introduced.

## Business insights and reporting

Each dashboard explains its currently displayed findings, recommended actions and
expected business impact. Open **Management reports & exports** to download
the current dashboard as a standalone, print-ready HTML report or a CSV of
its business insights. Open the HTML file in your browser and use Ctrl+P →
Save as PDF for a printable copy.

Visit the six dashboards under the same billing filters to build a consolidated
report. The report includes the last successfully rendered snapshot of each
compatible dashboard, matching dataset revision, currency, date range and
providers. Narrowed resource/service or anomaly drill-downs are downloadable
individually but do not contribute to the consolidated report. The readiness
table explains which snapshots are missing, narrowed or mismatched. Reports
are labeled partial until all six are available; imported billing without
unit-economics telemetry may therefore remain partial. Snapshots include
displayed KPIs, cost basis, assumptions, findings, next actions and time of
generation. They do not recalculate unseen pages or add unlike metrics together.

### Billing data quality

Cloud Cost Analysis includes a scoped data-quality panel with observed date
coverage, missing provider-days and date intervals, unassigned ownership and
signed net unassigned costs. Coverage describes observations within the selected
scope, not a guarantee of source completeness or a finding of billing error.
The panel includes CSV exports for all provider coverage and missing intervals.

## Run locally

Use a trusted Python environment with compatible dependencies (Python 3.11 or 3.12 recommended).
From the repository root:

```bash
python -m pip install -r requirements.txt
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

## Enterprise workspace (v0.5.1)
Exactly six dashboards. The Action Center is a tab of Cost Optimization, not a separate sidebar page. Brand mark, daily rotating thought, dark/light CSS and Plotly themes, centralized dataset and billing controls, and executive-style KPI cards, paired charts, business insights and recommendations are shared across all six pages. Detailed controls and analytical reports remain available below the overview. Native Streamlit controls and tables may retain their framework styling.
 
### Billing Data Hub
Open Cloud Cost Analysis and expand Billing Data Hub. Select a CSV or Parquet file and map each required field. Normalized and FOCUS-inspired subset; provider-specific exports require manual mapping/preparation. No cloud API connection or full FOCUS compliance. Charges are grouped by charge start date (UTC for timezone-aware data), not prorated. Both billed and effective cost must be in cent precision. Limits: 25 MB, 300,000 rows; no currency conversion. Duplicates are reported and retained for review. Optional dimensions may be Unknown. Only activate after reviewing totals.
 
Imported billing is stored in the current session's memory. It never overwrites the demo CSV or DuckDB file. Switch back to Demo or remove the import using the top dataset control. Real operational telemetry is not present; the Unit Economics simulation is available only with the original Demo dataset. Use local CMD when handling confidential exports; this public demo has no enterprise identity or access-control layer.
 
### Action Center
Independent recommendations, priority, status, owner and notes. State/history are session-only. Export before ending the session. No verified savings are inferred. See UPDATE_v0.5.0.md.
