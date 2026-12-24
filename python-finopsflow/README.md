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

From the repository root, install dependencies, load the billing export into
the shared DuckDB database, and start the application:

```powershell
pip install -r python-finopsflow/requirements.txt
python python-finopsflow/database.py
python -m streamlit run python-finopsflow/app.py
```

Use the sidebar to switch between Executive Overview, Cloud Cost Analysis,
Unit Economics, Cost Allocation, Anomaly Detection, and Cost Optimization
without restarting Streamlit.

To run Unit Economics directly:

```powershell
python -m streamlit run python-finopsflow/dashboards/unit_economics.py
```

All pages share date, provider, region, service, business-unit, and charge-category
filters. Unit economics uses resource and charge-record counts from the billing
export to calculate cost per resource and cost per charge record.

## Cost allocation dashboard

Start the allocation dashboard from the project root with:

```powershell
python -m streamlit run python-finopsflow/dashboards/cost_allocation.py
```

Its filters apply before effective cost is grouped by business unit, provider,
region, service, and resource.