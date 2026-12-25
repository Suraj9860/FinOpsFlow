# FinOpsFlow

FinOpsFlow includes a browser-based cloud cost dashboard and a Streamlit
dashboard. The browser app provides the platform views, cost optimization,
unit economics, and CSV upload flow. The Streamlit app contains six
dashboard pages, including cost optimization and allocation analysis.

## Run

Serve the browser app from the repository root, then open
`http://localhost:8000`:

```powershell
python -m http.server 8000
```

Run the Streamlit app with Python 3.11 or newer:

```powershell
pip install -r requirements.txt
python -m streamlit run app.py
```

## Python unit economics and allocation dashboard

The standalone Python dashboard project lives in
[`python-finopsflow/README.md`](python-finopsflow/README.md). From the
repository root, install its dependencies, load an authorized local billing
export, and start it with:

```powershell
pip install -r python-finopsflow/requirements.txt
python python-finopsflow/database.py
python -m streamlit run python-finopsflow/app.py
```

Its billing export is not included in the repository. Place an authorized
`FinOpsFlow_Billing.csv` file in `python-finopsflow/data/` before loading data.

## Data

`data/FinOpsFlow_Billing.csv` contains synthetic USD billing records, not
real company data. It is a FOCUS-style subset, not full FOCUS compliance.
Dates are UTC days; costs include signed credits. `BusinessUnit` is a
synthetic extension and `ResourceId` identifies a simulated resource.
`BilledCost` is invoiced cost; `EffectiveCost` is simulated amortized cost.
Do not interpret their difference as savings.

For real data, download from https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data and enter the local CSV, CSV.GZ or Parquet path in the sidebar. Check license before redistribution. Raw and cleaned data directories are ignored by Git except for placeholders. Loader requires valid dates, currency and costs; it does not normalize native provider exports.

## Team integration
The Streamlit pages are under `dashboards/`; the browser app is assembled from
`modules/` and `data/`. The Cost Optimization page includes savings levers,
service mix, anomaly flags, and business-unit cost allocation. Reuse
`common.data.filtered_data()` in Streamlit pages and `FinOps.register(...)`
for browser modules.

## Cost optimization

Both dashboards use planning-rate estimates for compute, database, storage,
data, and network levers. These are directional estimates, not provider
quotes. The Streamlit dashboard reads `data/FinOpsFlow_Billing.csv` by default.

## Expanded development data

The dataset has 538,856 rows across 365 days in 2025, 1,440 simulated
resources, 15 services, 4 region labels, and 5 business units. It includes
13,256 credit rows, growth, weekday patterns, and injected AWS EC2 and Azure
SQL cost spikes. All data is synthetic; it contains no actual cloud usage or
customer telemetry.
