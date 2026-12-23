# FinOpsFlow v0.2.2
FinOpsFlow contains a browser-based dashboard and a Streamlit dashboard. The
browser app is available at `index.html`; the Streamlit app is launched from
the repository root with `python -m streamlit run app.py`.

## Run
Python 3.11 recommended. From the project root: `pip install -r requirements.txt`, then `python -m streamlit run app.py`.

## Data
`data/demo_billing.csv` contains synthetic USD billing records, not real company data. FOCUS-style subset, not full FOCUS compliance. Dates are UTC days; costs include signed credits. BusinessUnit is a synthetic extension. ResourceId identifies a simulated resource. BilledCost is invoiced cost; EffectiveCost is simulated amortized cost. Do not interpret their difference as savings.

For real data, download from https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data and enter the local CSV, CSV.GZ or Parquet path in the sidebar. Check license before redistribution. Raw and cleaned data directories are ignored by Git except for placeholders. Loader requires valid dates, currency and costs; it does not normalize native provider exports.

## Team integration
Each member edits their assigned dashboards/<number>_<name>/dashboard.py. The Cost Optimization page includes savings levers, service mix, anomaly flags, and business-unit cost allocation. Other dashboard pages remain prototypes. Reuse common.data.filtered_data(). Coordinate changes to shared files. Current loader is in-memory; large-scale processing, dbt and ClickHouse remain pending.

## Cost optimization
The Streamlit dashboard uses planning-rate estimates for compute, database,
storage, data, and network levers. These are directional estimates, not
provider quotes. Run it from the repository root with `python -m streamlit run
app.py`; the default data source is `data/FinOpsFlow_Billing.csv`.

## Expanded development data
538,856 rows across 365 days in 2025, 1,440 simulated resources, 15 services, 4 region labels and 5 business units. Includes 13,256 credit rows, growth, weekday patterns and injected AWS EC2 and Azure SQL cost spikes. All data is synthetic. No actual cloud utilization or customer telemetry is included.

## Upgrade
Remove the old pages/ directory from your existing repository to avoid maintaining duplicate dashboards. Upload the contents of this package to the repository root. Use Git or GitHub Desktop for the 43 MB CSV (browser upload limit is 25 MB per file).
