# FinOpsFlow

FinOpsFlow is an internship project for exploring cloud costs and business
metrics with Python.

## Shared UI theme

The shared Streamlit and Plotly design system lives in `utils/theme.py`.
Dark dashboard pages can import `apply_theme` and `style_plotly_chart`. The Unit
Economics page uses `apply_light_theme` and `style_light_plotly_chart` for its
white and light-blue presentation. Both themes share `style_section_header`.

## Billing data

The billing export is not included in this public repository. To run the
dashboards, place an authorized `FinOpsFlow_Billing.csv` file in the `data`
directory before running `python database.py`. The export is ignored by Git.

## Unit economics dashboard

Install dependencies with `pip install -r requirements.txt`, then load the
billing export into the shared DuckDB database by running `python database.py`.
Start the main FinOpsFlow application from the project root with:

```shell
streamlit run app.py
```

Use the sidebar to switch between Executive Overview, Cloud Cost Analysis,
Unit Economics, Cost Allocation, Anomaly Detection, and Cost Optimization
without restarting Streamlit.

To run Unit Economics directly:

```shell
streamlit run dashboards/unit_economics.py
```

All pages share date, provider, region, service, business-unit, and charge-category
filters. Unit economics uses resource and charge-record counts from the billing
export to calculate cost per resource and cost per charge record, including
service-level cost share and unit-cost comparisons. Cloud Cost Analysis includes
monthly billed/effective cost trends and a service-level cost and resource
breakdown.

## Cloud cost data ingestion and analysis

Use **Cloud Cost Data Ingestion** in the sidebar to upload a CSV with these
columns: `record_id`, `date`, `cloud_provider`, `service`, `department`,
`team`, `project`, and `cost_usd`. The upload is cleaned by trimming text,
dropping fully blank rows, parsing dates, and validating required values,
unique record IDs, and non-negative finite costs. Invalid data is rejected
before the database is changed.

After loading the validated CSV, open **Uploaded Cost Analysis** to compare
total cloud costs by provider, service, project, and month. Uploading replaces
only the cloud-cost records; the billing dashboard data remains separate.

## Cost allocation dashboard

Start the allocation dashboard from the project root with:

```shell
streamlit run dashboards/cost_allocation.py
```

Its filters apply before effective cost is grouped by business unit, provider,
region, service, and resource.