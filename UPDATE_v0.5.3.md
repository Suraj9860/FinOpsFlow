# FinOpsFlow v0.5.3 — Enterprise Reporting & Data Quality

## What's new

- **Management reports & exports:** each of the existing six dashboards supports
  a self-contained, print-ready HTML report with its displayed KPIs, timestamp,
  billing scope, basis, assumptions, findings and recommended actions. The
  business-insights CSV export remains available. Open the HTML report in a
  browser and print or choose Save as PDF; no PDF package is required.
- **Scope-checked consolidated reporting:** visit the six pages with identical
  dataset revision, date range, currency and provider selection. Only matching,
  full-scope snapshots are consolidated; incompatible snapshots and narrower
  drill-downs are identified in the readiness table. A partial report is labeled
  as such. Reports use successful session snapshots and do not run unseen pages
  in the background. Imported billing without activity telemetry may not produce
  a Unit Economics snapshot.
- **Data quality:** Cloud Cost Analysis reports observed date coverage, missing
  provider-days/date intervals, unassigned ownership rows and signed unassigned
  net cost (including credits). Download full quality tables as CSV.
  Observation gaps are not proof of missing charges, and signed net cost can
  be zero even when unassigned charges and credits exist.
- **Presentation:** existing dark dashboard theme, branding and four-card KPI
  layouts are preserved. Daily trend axes have additional edge spacing.

## Dashboard count: unchanged

1. Executive Overview
2. Cloud Cost Analysis
3. Unit Economics
4. Cost Allocation
5. Anomaly Detection
6. Cost Optimization

No new dashboard, dependency, billing CSV or warehouse migration.

## Install from v0.5.2 (Windows CMD)

Run from your repository root with the FinOps053.py installer in that directory:

```cmd
python FinOps053.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```

The installer checks expected source versions, backs up changed files outside
the repository, and refuses unidentified local changes rather than overwriting
them. It can be rerun safely.

## Verify

- Confirm exactly six sidebar dashboards and the Executive Overview design.
- Visit each dashboard using the same filters and open Management reports &
  exports; readiness should reach 6/6 for the supported demo dataset.
- Change the date range; unmatched snapshots are excluded. Apply a narrower
  service or resource selection and verify the page report remains separate.
- In Cloud Cost Analysis, expand Billing data quality and download its CSVs.
- Open a management report HTML file and inspect print preview (Ctrl+P).
- Run the automated test suite, including report scope, HTML escaping and
  interval/ownership/credit edge cases.

Suggested commit: `feat: v0.5.3 - Management reporting and billing data quality`
